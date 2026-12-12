"""Read-only root-side snapshot; never start, stop or alter a VPN."""
import json
import os
import subprocess
import sys

from .privileged import authorized_invocation
from .token_ops import readiness

KEYS = ("processes", "units", "ipv4_rules", "ipv6_rules",
        "ipv4_routes", "ipv6_routes", "interface")
ENV = {"PATH": "/usr/bin", "LANG": "C", "LC_ALL": "C"}


def run(command):
    return subprocess.run(command, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          cwd="/", env=ENV, timeout=5, check=False)


def processes():
    result = run(("/usr/bin/pgrep", "-x", "hide.me"))
    if result.returncode == 1 and not result.stdout.strip():
        return "clear"
    if result.returncode == 0 and result.stdout.strip():
        return "conflict"
    return "unknown"


def units():
    result = run(("/usr/bin/systemctl", "list-units", "--all", "--plain",
                  "--no-legend", "--no-pager", "--full", "hide.me@*.service"))
    if result.returncode != 0:
        return "unknown"
    for line in result.stdout.decode("utf-8").splitlines():
        if not line.strip():
            continue
        fields = line.split()
        if len(fields) < 4 or not fields[0].startswith("hide.me@") or not fields[0].endswith(".service"):
            return "unknown"
        if fields[2] != "inactive" or fields[3] != "dead":
            return "conflict"
    return "clear"


def ip_objects(*args):
    result = run(("/usr/bin/ip", "-j", "-N", *args))
    if result.returncode != 0 or len(result.stdout) > 2**20:
        raise ValueError
    objects = json.loads(result.stdout)
    if not isinstance(objects, list) or any(not isinstance(x, dict) for x in objects):
        raise ValueError
    return objects


def table_state(family, rules):
    args = ("rule", "show") if rules else ("route", "show", "table", "all")
    objects = ip_objects(family, *args)
    # Match monitor.residue: empty policy rules cannot establish a clean state.
    if rules and not objects:
        return "unknown"
    for obj in objects:
        table = obj.get("table")
        if table in (55555, "55555"):
            return "conflict"
        # Numeric output should not use arbitrary names. The standard names
        # are accepted for compatibility with iproute2 versions.
        if table is not None and not (
                type(table) is int or isinstance(table, str)
                and (table.isascii() and table.isdecimal()
                     or table in ("local", "main", "default", "unspec"))):
            return "unknown"
    return "clear"


def interface():
    objects = ip_objects("link", "show")
    if not objects or any(not isinstance(x.get("ifname"), str) for x in objects):
        return "unknown"
    return "conflict" if any(x["ifname"] == "vpn" for x in objects) else "clear"


def safe(check):
    try:
        return check()
    except Exception:
        return "unknown"


def snapshot():
    return {"version": 1, "token": safe(readiness), "checks": {
        "processes": safe(processes), "units": safe(units),
        "ipv4_rules": safe(lambda: table_state("-4", True)),
        "ipv6_rules": safe(lambda: table_state("-6", True)),
        "ipv4_routes": safe(lambda: table_state("-4", False)),
        "ipv6_routes": safe(lambda: table_state("-6", False)),
        "interface": safe(interface),
    }}


def main():
    if not authorized_invocation(os.geteuid(), sys.argv[1:], os.environ.get("PKEXEC_UID")):
        return 2
    print(json.dumps(snapshot(), separators=(",", ":")))
    return 0
