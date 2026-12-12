"""Unprivileged local observations; no pkexec, sockets or network requests."""
import json
import os
from pathlib import Path
import subprocess

from .live_protocol import SWITCH_MARKER

ENV = {"PATH": "/usr/bin", "LANG": "C", "LC_ALL": "C"}
UNIT = "hideme-gui-live.service"
MESSAGES = {
    "idle": "Managed backend inactive; known VPN routes absent. Private recovery records are not checked by the monitor.",
    "guarded": "VPN routes observed with a switch guard marker. Guard health unverified. Use authorized status in Details.",
    "routes": "Managed backend running; tested IPv4 and IPv6 routes use vpn. Protection unverified.",
    "degraded": "Backend running but expected tunnel routes are missing or unverified.",
    "transition": "Backend changing state; traffic protection unverified.",
    "recovery": "Backend failed or VPN routing residue detected. Recovery required.",
    "unknown": "Local state unavailable; protection unverified.",
}


def run(*args):
    result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, cwd="/", env=ENV,
                            timeout=2, check=False)
    if result.returncode != 0 or len(result.stdout) > 2**20:
        raise ValueError
    return result.stdout


def unit():
    raw = run("/usr/bin/systemctl", "show", "--no-pager",
              "--property=LoadState,ActiveState,SubState,MainPID", UNIT)
    fields = dict(line.split("=", 1) for line in raw.decode("ascii").splitlines())
    if fields.get("LoadState") != "loaded":
        raise ValueError
    pid = int(fields["MainPID"])
    if pid < 0:
        raise ValueError
    return fields["ActiveState"], fields["SubState"], pid


def ip(*args):
    obj = json.loads(run("/usr/bin/ip", "-j", "-N", *args))
    if not isinstance(obj, list) or any(not isinstance(item, dict) for item in obj):
        raise ValueError
    return obj


def table_known(item):
    value = item.get("table")
    if value is None or type(value) is int:
        return value
    if isinstance(value, str):
        if value.isascii() and value.isdecimal():
            return int(value)
        if value in ("local", "main", "default", "unspec"):
            return value
    raise ValueError


def switch_guard_pending():
    try:
        Path(SWITCH_MARKER).lstat()
        return True
    except FileNotFoundError:
        return False


def residue():
    checks = [switch_guard_pending()]
    for family in ("-4", "-6"):
        for args in (("rule", "show"), ("route", "show", "table", "all")):
            entries = ip(family, *args)
            if args[0] == "rule" and not entries:
                raise ValueError
            checks.append(any(table_known(entry) == 55555 for entry in entries))
    links = ip("link", "show")
    if not links or any(not isinstance(link.get("ifname"), str) for link in links):
        raise ValueError
    checks.append(any(link["ifname"] == "vpn" for link in links))
    return any(checks)


def route_is_vpn(family, destination):
    # Kernel route lookup only; no packets are sent.
    routes = ip(family, "route", "get", destination)
    return len(routes) == 1 and routes[0].get("dev") == "vpn" and table_known(routes[0]) == 55555


def counter(name):
    try:
        path = Path("/sys/class/net/vpn/statistics") / name
        with path.open("rb") as stream:
            value = int(stream.read(32))
        return value if 0 <= value < 2**64 else None
    except (OSError, ValueError):
        return None


def interface_index():
    try:
        with Path("/sys/class/net/vpn/ifindex").open("rb") as stream:
            value = int(stream.read(32))
        return value if 0 < value < 2**31 else None
    except (OSError, ValueError):
        return None


def sample():
    state, rx, tx, identity = "unknown", None, None, None
    try:
        active, sub, pid = unit()
        if active == "active" and sub == "running" and pid > 0:
            before_index = interface_index()
            try:
                routed = route_is_vpn("-4", "1.1.1.1") and route_is_vpn("-6", "2606:4700:4700::1111")
            except (OSError, ValueError, subprocess.SubprocessError, RecursionError):
                routed = False
            # A retained lab marker can be intentional. Its presence alone
            # proves neither guard health nor cleanup failure.
            if switch_guard_pending():
                state = "guarded" if routed else "recovery"
                if routed and before_index != interface_index():
                    state = "unknown"
            elif routed:
                state = "routes"
                rx, tx = counter("rx_bytes"), counter("tx_bytes")
                after_index = interface_index()
                if before_index != after_index:
                    state, rx, tx, identity = "unknown", None, None, None
                elif before_index is None:
                    rx, tx = None, None
                else:
                    identity = [pid, before_index]
            else:
                state = "degraded"
        elif active == "inactive" and sub == "dead" and pid == 0:
            state = "recovery" if residue() else "idle"
        elif active == "failed":
            state = "recovery"
        elif active in ("activating", "deactivating", "reloading"):
            state = "transition"
        # Reject a sample if the service changed while observing routes.
        if unit() != (active, sub, pid):
            state, rx, tx, identity = "unknown", None, None, None
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, RecursionError):
        state, rx, tx, identity = "unknown", None, None, None
    return {"version": 2, "state": state, "rx": rx, "tx": tx, "identity": identity}


def parse_reply(raw):
    if len(raw) > 1024:
        raise ValueError
    obj = json.loads(raw)
    if (not isinstance(obj, dict) or set(obj) != {"version", "state", "rx", "tx", "identity"}
            or type(obj["version"]) is not int or obj["version"] != 2
            or not isinstance(obj["state"], str) or obj["state"] not in MESSAGES):
        raise ValueError
    identity = obj["identity"]
    if identity is not None and (obj["state"] != "routes"
            or not isinstance(identity, list) or len(identity) != 2
            or any(type(x) is not int or not 0 < x < 2**31 for x in identity)):
        raise ValueError
    for key in ("rx", "tx"):
        value = obj[key]
        if value is not None and (obj["state"] != "routes" or identity is None or type(value) is not int
                                  or not 0 <= value < 2**64):
            raise ValueError
    return obj


def main():
    import sys
    if os.geteuid() == 0 or sys.argv[1:]:
        return 2
    print(json.dumps(sample(), separators=(",", ":")))
    return 0
