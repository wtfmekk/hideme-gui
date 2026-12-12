"""Strict sanitized snapshot parser and explicit read-only CLI."""
import json
import os
import subprocess

from .helper_client import PKEXEC_ERRORS
from .monitor import switch_guard_pending

COMMAND = ("/usr/bin/pkexec", "/usr/lib/hideme-gui/preflight-helper")
LABELS = {
    "processes": "hide.me processes", "units": "Official systemd instances",
    "ipv4_rules": "IPv4 policy rules", "ipv6_rules": "IPv6 policy rules",
    "ipv4_routes": "IPv4 table 55555", "ipv6_routes": "IPv6 table 55555",
    "interface": "Interface vpn",
}
TOKENS = {
    "present_unverified": "Token present; acceptance not verified by this check",
    "missing": "Token missing", "unsafe": "Unsafe token path or permissions",
    "malformed": "Malformed token", "unknown": "Token check unavailable",
}


def parse_reply(raw):
    if len(raw) > 2048:
        raise ValueError
    obj = json.loads(raw)
    if (not isinstance(obj, dict) or set(obj) != {"version", "token", "checks"}
            or type(obj["version"]) is not int or obj["version"] != 1
            or not isinstance(obj["token"], str) or obj["token"] not in TOKENS
            or not isinstance(obj["checks"], dict) or set(obj["checks"]) != set(LABELS)
            or any(not isinstance(x, str) or x not in ("clear", "conflict", "unknown")
                   for x in obj["checks"].values())):
        raise ValueError
    return obj


def ready(obj):
    return obj["token"] == "present_unverified" and all(
        x == "clear" for x in obj["checks"].values())


def summary(obj):
    lines = [TOKENS[obj["token"]]]
    lines.extend(f"{label}: {obj['checks'][key]}" for key, label in LABELS.items())
    lines.append("Snapshot clear. This check did not start a VPN connection." if ready(obj)
                 else "Preflight blocked; resolve conflicts or unknown checks.")
    lines.append("Read-only snapshot, not proof of VPN protection or absence of other VPNs.")
    return "\n".join(lines)


def main():
    import sys
    if os.geteuid() == 0 or sys.argv[1:]:
        print("Run hideme-gui-preflight as a normal user without arguments.")
        return 2
    if not os.path.isfile(COMMAND[1]):
        print("Preflight helper not installed.")
        return 1
    try:
        result = subprocess.run(COMMAND, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, cwd="/", timeout=180, check=False)
        if result.returncode in PKEXEC_ERRORS:
            print(PKEXEC_ERRORS[result.returncode].value)
            return 1
        if result.returncode != 0:
            raise ValueError
        obj = parse_reply(result.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError, RecursionError):
        print("Preflight unavailable or invalid response.")
        return 1
    print(summary(obj))
    try:
        if switch_guard_pending():
            print("Switch guard journal present; explicit Disconnect/recovery required.")
            return 1
    except OSError:
        print("Switch guard journal unavailable; preflight blocked.")
        return 1
    return 0 if ready(obj) else 1
