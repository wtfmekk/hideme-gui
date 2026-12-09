"""Local, unprivileged diagnostic snapshot. No packets or raw network identifiers."""
import ipaddress
import os
from pathlib import Path
import stat
import sys

from . import monitor

DESTINATIONS = {
    "-4": ("1.1.1.1", "208.67.222.222"),
    "-6": ("2606:4700:4700::1111", "2620:119:35::35"),
}
LIMIT = 65536


def safe(fn):
    try:
        return fn()
    except Exception:
        return "unknown"


def route_kind(family, destination):
    entries = monitor.ip(family, "route", "get", destination)
    if len(entries) != 1:
        return "unknown"
    entry = entries[0]
    table = monitor.table_known(entry)
    dev = entry.get("dev")
    if table == 55555 and dev == "vpn":
        return "vpn"
    if table == 55555 and dev == "lo":
        return "loopback_hold"
    if isinstance(dev, str) and dev:
        return "other"
    return "unknown"


def combined_routes(family):
    results = [safe(lambda: route_kind(family, address)) for address in DESTINATIONS[family]]
    return "/".join(results)


def guard(family):
    rules = monitor.ip(family, "rule", "show")
    routes = monitor.ip(family, "route", "show", "table", "all")
    if not rules:
        return "unknown"
    # Parse all table identifiers before declaring absence.
    rule_tables = [monitor.table_known(rule) for rule in rules]
    route_tables = [monitor.table_known(route) for route in routes]
    rule_present = any(table == 55555 and rule.get("priority") in (10, "10")
                       for table, rule in zip(rule_tables, rules))
    loopback = any(table == 55555 and route.get("dev") == "lo"
                   and route.get("dst") in ("default", "0.0.0.0/0", "::/0")
                   for table, route in zip(route_tables, routes))
    if rule_present and loopback:
        return "present"
    if 55555 in rule_tables or 55555 in route_tables:
        return "partial"
    return "absent"


def read_nameservers(path=Path("/etc/resolv.conf")):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError
    addresses = []
    for line in raw.decode("ascii").splitlines():
        fields = line.split("#", 1)[0].split(";", 1)[0].split()
        if fields and fields[0] == "nameserver":
            if len(fields) != 2 or "%" in fields[1] or len(addresses) >= 16:
                raise ValueError
            addresses.append(ipaddress.ip_address(fields[1]))
    return addresses


def dns_routes():
    addresses = read_nameservers()
    if not addresses:
        return "unknown"
    outcomes = set()
    for address in addresses:
        if address.is_loopback:
            outcomes.add("local_stub_unverified")
        else:
            family = "-4" if address.version == 4 else "-6"
            outcomes.add(safe(lambda: route_kind(family, str(address))))
    # Only coarse outcomes; no nameserver addresses, counts or raw content.
    return "/".join(sorted(outcomes))


def snapshot():
    try:
        before = monitor.unit()
    except Exception:
        before = None
    results = {
        "IPv4 route samples": safe(lambda: combined_routes("-4")),
        "IPv6 route samples": safe(lambda: combined_routes("-6")),
        "IPv4 hold rule/default": safe(lambda: guard("-4")),
        "IPv6 hold rule/default": safe(lambda: guard("-6")),
        "Configured resolver routes": safe(dns_routes),
    }
    try:
        after = monitor.unit()
    except Exception:
        after = None
    if before is None or before != after:
        return {"Managed backend": "unknown", **dict.fromkeys(results, "unknown")}
    active, sub, pid = before
    if active == "active" and sub == "running" and pid > 0:
        state = "running"
    elif active == "inactive" and pid == 0:
        state = "inactive"
    elif active == "failed":
        state = "failed"
    elif active in ("activating", "deactivating", "reloading"):
        state = "transition"
    else:
        state = "unknown"
    return {"Managed backend": state, **results}


def main():
    if os.geteuid() == 0 or sys.argv[1:]:
        print("Run hideme-gui-leak-check as a normal user without arguments.")
        return 2
    for label, outcome in snapshot().items():
        print(f"{label}: {outcome}")
    marker = safe(lambda: "present" if monitor.switch_guard_pending() else "absent")
    print("Experimental switch guard journal: " + marker + " (not a firewall verification)")
    print("Local route observations only. No packets sent; not a leak-test pass.")
    return 0
