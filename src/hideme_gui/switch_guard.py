"""VM-only, same-boot switch egress guard. Caller holds live operation lock.

A separate nftables inet table survives backend teardown and cancellation.
Only a fixed, root-configured transport mark and lo/vpn egress are permitted.
This is an experimental candidate, not a packet-level protection guarantee.
No arbitrary nft commands, ruleset flush, remote calls or automatic release.
"""
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess

from . import preflight, recovery
from .live_protocol import SWITCH_MARK, SWITCH_MARKER

GATE = Path("/etc/hideme-gui/enable-guarded-switch")
MARKER = Path(SWITCH_MARKER)
TABLE = "hideme_gui_switch"
CHAINS = ("output", "postrouting")
PRIORITY = 300
NFT = "/usr/bin/nft"
LIMIT = 1024 * 1024
TAG = re.compile(r"hideme-gui:[0-9a-f]{32}")


def lab_enabled():
    try:
        for parent in GATE.parents:
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                return False
        info = GATE.lstat()
        return (stat.S_ISREG(info.st_mode) and info.st_uid == 0
                and info.st_nlink == 1 and not info.st_mode & 0o022)
    except OSError:
        return False


def pending():
    # Any object at this fixed path is a blocker, not proof of protection.
    try:
        MARKER.lstat()
        return True
    except FileNotFoundError:
        return False


def read_tag():
    fd = os.open(MARKER, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
            raise ValueError
        tag = stream.read(128).decode("ascii")
    if TAG.fullmatch(tag) is None:
        raise ValueError
    return tag


def create_tag():
    tag = "hideme-gui:" + secrets.token_hex(16)
    fd = os.open(MARKER, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW |
                 os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as stream:
        stream.write(tag)
        stream.flush()
        os.fsync(stream.fileno())
    return tag


def nft(*args, data=None):
    result = subprocess.run((NFT, *args), input=data if data is not None else b"",
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            cwd="/", env=preflight.ENV, timeout=8, check=False)
    if result.returncode != 0 or len(result.stdout) > LIMIT:
        raise ValueError
    return result.stdout


def objects(raw):
    obj = json.loads(raw)
    if not isinstance(obj, dict) or set(obj) != {"nftables"} or not isinstance(obj["nftables"], list):
        raise ValueError
    items = []
    for item in obj["nftables"]:
        if not isinstance(item, dict) or len(item) != 1:
            raise ValueError
        kind, value = next(iter(item.items()))
        if not isinstance(value, dict):
            raise ValueError
        if kind != "metainfo":
            items.append((kind, value))
    return items


def tables():
    result = []
    for kind, item in objects(nft("-j", "list", "tables")):
        if kind != "table" or not isinstance(item.get("family"), str) or not isinstance(item.get("name"), str):
            raise ValueError
        result.append((item["family"], item["name"]))
    if len(result) != len(set(result)):
        raise ValueError
    return result


def rule_expression(key, value):
    return [{"match": {"op": "==", "left": {"meta": {"key": key}}, "right": value}},
            {"accept": None}]


def expected_rules():
    return [rule_expression("oifname", "lo"), rule_expression("oifname", "vpn"),
            rule_expression("mark", SWITCH_MARK)]


def check_table(raw, tag):
    """Require the complete fixed table, both hooks and every exact rule.

    Refuse unknown expressions, flags, chains and additions. Handles are
    kernel-issued metadata; use the table handle for targeted deletion.
    """
    if TAG.fullmatch(tag) is None:
        raise ValueError
    table = None
    chains = {}
    rules = {chain: [] for chain in CHAINS}
    for kind, item in objects(raw):
        if item.get("family") != "inet":
            raise ValueError
        handle = item.get("handle")
        if type(handle) is not int or handle <= 0:
            raise ValueError
        if kind == "table":
            if (table is not None or item.get("name") != TABLE or item.get("comment") != tag
                    or set(item) - {"family", "name", "comment", "handle", "flags"}
                    or item.get("flags", []) != []):
                raise ValueError
            table = handle
        elif kind == "chain":
            name = item.get("name")
            if (name not in CHAINS or name in chains or item.get("table") != TABLE
                    or item.get("type") != "filter" or item.get("hook") != name
                    or item.get("prio") != PRIORITY or item.get("policy") != "drop"
                    or set(item) - {"family", "table", "name", "handle", "type", "hook", "prio", "policy"}):
                raise ValueError
            chains[name] = handle
        elif kind == "rule":
            name = item.get("chain")
            if (name not in CHAINS or item.get("table") != TABLE
                    or set(item) - {"family", "table", "chain", "handle", "expr"}):
                raise ValueError
            rules[name].append(item.get("expr"))
        else:
            raise ValueError
    if table is None or set(chains) != set(CHAINS) or any(rules[name] != expected_rules() for name in CHAINS):
        raise ValueError
    return table


def table_handle(tag):
    return check_table(nft("-a", "-j", "list", "table", "inet", TABLE), tag)


def batch(tag):
    if TAG.fullmatch(tag) is None:
        raise ValueError
    commands = [f'create table inet {TABLE} {{ comment "{tag}"; }}']
    for chain in CHAINS:
        commands.append(f"add chain inet {TABLE} {chain} {{ type filter hook {chain} priority {PRIORITY}; policy drop; }}")
        commands.extend((f'add rule inet {TABLE} {chain} oifname "lo" accept',
                         f'add rule inet {TABLE} {chain} oifname "vpn" accept',
                         f"add rule inet {TABLE} {chain} meta mark {hex(SWITCH_MARK)} accept"))
    return ("\n".join(commands) + "\n").encode("ascii")


def verified():
    try:
        return (tables() == [("inet", TABLE)] and table_handle(read_tag()) > 0)
    except Exception:
        return False


def ensure():
    """Only create in an otherwise empty nftables test environment.

    Retain the marker on any uncertain apply; never tear down an existing
    VPN if the guard cannot be verified.
    """
    try:
        if pending():
            return verified()
        if tables():
            return False
        tag = create_tag()
        nft("-f", "-", data=batch(tag))
        return verified()
    except Exception:
        return False


def release():
    """Called only after an explicitly authorized, verified disconnect."""
    try:
        if not pending():
            return True
        tag = read_tag()
        if ("inet", TABLE) in tables():
            handle = table_handle(tag)
            nft("delete", "table", "inet", "handle", str(handle))
            if ("inet", TABLE) in tables():
                return False
        MARKER.unlink()
        return True
    except Exception:
        return False


def marked_transport():
    """Both RPDB rules and the actual WireGuard socket mark must agree."""
    try:
        current = recovery.inventory()
        for family in recovery.FAMILIES:
            rules = current[family]["rules"]
            if len(rules) != 1 or not recovery.marked_rule(rules[0]):
                return False
            routes = current[family]["routes"]
            if not any(x.get("dev") == "lo" and x.get("dst") in ("default", "0.0.0.0/0", "::/0")
                       for x in routes):
                return False
            if not any(x.get("dev") == "vpn" for x in routes):
                return False
        result = preflight.run(("/usr/bin/wg", "show", "vpn", "fwmark"))
        return result.returncode == 0 and recovery.numeric_mark(result.stdout.decode("ascii").strip()) == SWITCH_MARK
    except Exception:
        return False
