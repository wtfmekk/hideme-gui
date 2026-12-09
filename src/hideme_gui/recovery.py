"""Private same-boot recovery journal. Caller holds the live operation lock.

Only a confirmed managed session is eligible for targeted recovery. Exact
inventory comparison is conservative; other root tools are outside our lock.
No table flush, arbitrary commands, or raw diagnostic output.
"""
import base64
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import stat

from . import dns_guard, preflight
from .live_protocol import SWITCH_MARK

JOURNAL = Path("/run/hideme-gui-controller/recovery.json")
LIMIT = 4 * 1024 * 1024
FAMILIES = ("-4", "-6")


class ConfirmationError(ValueError):
    """Only fixed diagnostic categories; never include raw network data."""


def read_private(path=JOURNAL):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
            raise ValueError
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError
    obj = json.loads(raw)
    if (not isinstance(obj, dict) or obj.get("version") != 1
            or obj.get("phase") not in ("prepared", "confirmed")
            or not isinstance(obj.get("tag"), str)
            or not re.fullmatch(r"hideme-gui:[0-9a-f]{32}", obj["tag"])):
        raise ValueError
    return obj


def pending():
    try:
        JOURNAL.lstat()
        return True
    except FileNotFoundError:
        return False


def save(obj, *, replace=False):
    raw = json.dumps(obj, separators=(",", ":")).encode("ascii")
    if len(raw) > LIMIT:
        raise ValueError
    if not replace and pending():
        raise FileExistsError
    # Unique temporary file inside validated root-only lock directory.
    tmp = JOURNAL.with_name("recovery-" + secrets.token_hex(16))
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, JOURNAL)
    finally:
        tmp.unlink(missing_ok=True)


def resolver_read():
    """Retain contents and identity, not a path supplied by the GUI."""
    path = dns_guard.RESOLVER
    target = str(path.resolve(strict=True))
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError
        raw = stream.read(dns_guard.LIMIT + 1)
        if len(raw) > dns_guard.LIMIT:
            raise ValueError
        identity = [target, info.st_dev, info.st_ino, info.st_uid,
                    stat.S_IMODE(info.st_mode), info.st_nlink]
    return identity, base64.b64encode(raw).decode("ascii")


def prepare():
    if pending():
        return False
    identity, contents = resolver_read()
    if not baseline_agrees(contents):
        return False
    save({"version": 1, "phase": "prepared",
          "tag": "hideme-gui:" + secrets.token_hex(16),
          "dns_identity": identity, "dns_before": contents})
    return True


def run_ip(*args):
    result = preflight.run(("/usr/bin/ip", *args))
    if result.returncode != 0:
        raise ValueError


def table_entries(family, rules):
    args = ("rule", "show") if rules else ("route", "show", "table", "all")
    entries = preflight.ip_objects(family, *args)
    if rules and not entries:
        raise ValueError
    result = []
    for item in entries:
        table = item.get("table")
        if table in (55555, "55555"):
            result.append(item)
        elif table is not None and not (type(table) is int or
                isinstance(table, str) and (table.isascii() and table.isdecimal()
                    or table in ("local", "main", "default", "unspec"))):
            raise ValueError
    if len(result) > 128:
        raise ValueError
    return result


def link():
    links = preflight.ip_objects("-details", "link", "show")
    if not links or any(not isinstance(item.get("ifname"), str) for item in links):
        raise ValueError
    matches = [item for item in links if item["ifname"] == "vpn"]
    if not matches:
        return None
    if len(matches) != 1:
        raise ValueError
    item = matches[0]
    if item.get("linkinfo", {}).get("info_kind") != "wireguard":
        raise ValueError
    if type(item.get("ifindex")) is not int or item["ifindex"] <= 0:
        raise ValueError
    return {"index": item["ifindex"], "alias": item.get("ifalias", "")}


def numeric_mark(value):
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"(?:0x[0-9a-fA-F]+|[0-9]+)", value):
        return int(value, 16 if value.startswith("0x") else 10)
    raise ValueError


def marked_rule(item):
    try:
        return ("not" in item and (item["not"] is None or item["not"] is True)
                and numeric_mark(item.get("fwmark")) == SWITCH_MARK
                and numeric_mark(item.get("fwmask", 0xffffffff)) == 0xffffffff)
    except ValueError:
        return False


def rule_args(family, item):
    # Accept the original unmarked rule and the exact VM-only reserved mark.
    if (set(item) - {"priority", "src", "dst", "table", "protocol", "flags",
                    "not", "fwmark", "fwmask"}
            or item.get("priority") != 10 or item.get("src", "all") != "all"
            or item.get("dst", "all") != "all" or item.get("flags", []) != []
            or item.get("table") not in (55555, "55555")):
        raise ValueError
    if {"not", "fwmark", "fwmask"} & set(item):
        if not marked_rule(item):
            raise ValueError
        return (family, "rule", "del", "priority", "10", "not", "from", "all",
                "fwmark", hex(SWITCH_MARK) + "/0xffffffff", "table", "55555")
    return (family, "rule", "del", "priority", "10", "from", "all", "table", "55555")


def route_args(family, item):
    # Match exact recorded JSON first, then use unique destination/type plus
    # device, gateway and metric where present. Refuse multipath/unknown types.
    allowed = {"dst", "table", "type", "dev", "gateway", "protocol", "scope",
               "metric", "flags", "mtu", "metrics", "pref", "prefsrc"}
    if set(item) - allowed or item.get("table") not in (55555, "55555"):
        raise ValueError
    # iproute2 represents RTA_METRICS as a JSON array. Accept only MTU
    # metadata used by this backend; preserve the complete object in the
    # inventory and still require an exact match before any deletion.
    if "metrics" in item:
        metrics = item["metrics"]
        if (not isinstance(metrics, list) or len(metrics) != 1
                or not isinstance(metrics[0], dict) or set(metrics[0]) != {"mtu"}
                or type(metrics[0]["mtu"]) is not int
                or not 68 <= metrics[0]["mtu"] <= 65535):
            raise ValueError
    # ip -N prints RTN_THROW as "9" and may print RTN_UNICAST as
    # "1". Normalize only the deletion selector, never the raw inventory.
    kind = item.get("type", "unicast")
    if not isinstance(kind, str) or kind not in ("unicast", "throw", "1", "9"):
        raise ValueError
    kind = {"1": "unicast", "9": "throw"}.get(kind, kind)
    dst = item.get("dst")
    if dst != "default":
        if not isinstance(dst, str):
            raise ValueError
        # iproute2 omits /32 and /128 for host routes. ip_network
        # already accepts these; make the exact host prefix explicit.
        network = ipaddress.ip_network(dst, strict=True)
        if network.version != int(family[1]):
            raise ValueError
        dst = str(network)
    args = [family, "route", "del", kind, dst, "table", "55555"]
    dev = item.get("dev")
    if dev is not None:
        if dev not in ("vpn", "lo"):
            raise ValueError
        args += ["dev", dev]
    if kind == "unicast" and dev not in ("vpn", "lo"):
        raise ValueError
    if kind == "throw" and dev not in (None, "lo"):
        raise ValueError
    gateway = item.get("gateway")
    if gateway is not None:
        if not isinstance(gateway, str) or ipaddress.ip_address(gateway).version != int(family[1]):
            raise ValueError
        args += ["via", gateway]
    metric = item.get("metric")
    if metric is not None:
        if type(metric) is not int or not 0 <= metric < 2**32:
            raise ValueError
        args += ["metric", str(metric)]
    return tuple(args)


def inventory():
    result = {}
    for family in FAMILIES:
        rules = table_entries(family, True)
        routes = table_entries(family, False)
        if len(rules) > 1:
            raise ValueError
        for rule in rules:
            rule_args(family, rule)
        selectors = [route_args(family, item) for item in routes]
        if len(selectors) != len(set(selectors)):
            raise ValueError
        result[family] = {"rules": rules, "routes": routes}
    return result


def confirm(unit_info):
    stage = "journal"
    try:
        obj = read_private()
        if obj["phase"] != "prepared":
            raise ValueError
        stage = "service"
        unit = unit_info()
        if unit[0:2] != ("active", "running") or unit[2] <= 0:
            raise ValueError
        result = preflight.run(("/usr/bin/pgrep", "-x", "hide.me"))
        if (result.returncode != 0 or result.stdout.split() != [str(unit[2]).encode("ascii")]
                or preflight.units() != "clear"):
            raise ValueError
        stage = "interface"
        current = link()
        if current is None or current["alias"]:
            raise ValueError
        stage = "inventory"
        owned = inventory()
        if any(not owned[f]["rules"] or not owned[f]["routes"] for f in FAMILIES):
            raise ValueError
        stage = "resolver"
        identity, contents = resolver_read()
        if identity != obj["dns_identity"] or not baseline_agrees(obj["dns_before"]):
            raise ValueError
        stage = "tag"
        run_ip("link", "set", "dev", "vpn", "alias", obj["tag"])
        tagged = link()
        if tagged != {"index": current["index"], "alias": obj["tag"]}:
            raise ValueError
        stage = "service"
        if unit_info() != unit:
            raise ValueError
        stage = "journal"
        obj.update(phase="confirmed", link=tagged, inventory=owned, dns_connected=contents)
        save(obj, replace=True)
    except Exception:
        raise ConfirmationError(stage) from None


def subset(current, recorded):
    return all(item in recorded for item in current)


def validate_inventory(current, recorded):
    for family in FAMILIES:
        for kind in ("rules", "routes"):
            if not subset(current[family][kind], recorded[family][kind]):
                raise ValueError


def baseline_agrees(contents):
    raw = base64.b64decode(contents, validate=True)
    if len(raw) > dns_guard.LIMIT:
        return False
    fd = os.open(dns_guard.BASELINE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
            return False
        return stream.read(65) == hashlib.sha256(raw).hexdigest().encode("ascii")


def original_matches():
    try:
        obj = read_private()
        return resolver_read() == (obj["dns_identity"], obj["dns_before"])
    except Exception:
        return False


def resolver_restore(obj):
    identity, current = resolver_read()
    if identity != obj["dns_identity"]:
        return False
    if current == obj["dns_before"]:
        return True
    if current != obj["dns_connected"] or not baseline_agrees(obj["dns_before"]):
        return False
    # Only rewrite the same root-owned regular inode with unchanged session
    # contents. Do not follow a replacement target, truncate before checking,
    # replace symlinks, or change ownership/mode.
    target, dev, ino, uid, mode, nlink = identity
    if uid != 0 or mode & 0o022 or nlink != 1:
        return False
    for parent in Path(target).parents:
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            return False
    original = base64.b64decode(obj["dns_before"], validate=True)
    expected = base64.b64decode(obj["dns_connected"], validate=True)
    if len(original) > dns_guard.LIMIT or len(expected) > dns_guard.LIMIT:
        return False
    fd = os.open(target, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "r+b") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or
                [info.st_dev, info.st_ino, info.st_uid, stat.S_IMODE(info.st_mode),
                 info.st_nlink] != [dev, ino, uid, mode, nlink]):
            return False
        if resolver_read() != (identity, current) or stream.read(dns_guard.LIMIT + 1) != expected:
            return False
        stream.seek(0)
        stream.write(original)
        stream.truncate()
        stream.flush()
        os.fsync(stream.fileno())
    return resolver_read() == (identity, obj["dns_before"])


def recover(check_stopped):
    """Explicit authorization only; no action on missing/unconfirmed journal.

    Check competing processes, exact recorded subsets and tagged link before
    mutations. Recheck before every deletion. Keep journal on any failure.
    """
    try:
        obj = read_private()
        if obj["phase"] != "confirmed":
            return False
        def inspect():
            if not check_stopped() or preflight.processes() != "clear" or preflight.units() != "clear":
                raise ValueError
            current = link()
            if current is not None and current != obj["link"]:
                raise ValueError
            if current is None and any(item.get("dev") == "vpn"
                    for family in FAMILIES for item in table_entries(family, False)):
                raise ValueError
            state = inventory()
            validate_inventory(state, obj["inventory"])
            return current, state
        current, state = inspect()
        # Restore DNS before removing remaining hold routes. A foreign DNS
        # change blocks cleanup rather than silently overwriting it.
        if not resolver_restore(obj):
            return False
        current, state = inspect()
        if current is not None:
            run_ip("link", "del", "dev", "vpn")
        # Link deletion removes its dependent routes. Remove only surviving
        # recorded routes and rules; no flush. Rules last.
        for kind in ("routes", "rules"):
            for family in FAMILIES:
                _, state = inspect()
                for item in state[family][kind]:
                    _, fresh = inspect()
                    if item not in fresh[family][kind]:
                        continue
                    args = route_args(family, item) if kind == "routes" else rule_args(family, item)
                    run_ip(*args)
        current, state = inspect()
        return current is None and all(not state[f][k] for f in FAMILIES for k in ("rules", "routes"))
    except Exception:
        return False


def clear():
    JOURNAL.unlink(missing_ok=True)

def restore_dns_if_confirmed():
    try:
        obj = read_private()
        return obj["phase"] == "confirmed" and resolver_restore(obj)
    except Exception:
        return False
