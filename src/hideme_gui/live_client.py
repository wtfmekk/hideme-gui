"""Explicit unprivileged controller client; sanitized local results only."""
import os
import subprocess
import sys

from .live_protocol import valid_args, parse_reply, MESSAGES

COMMAND = ("/usr/bin/pkexec", "/usr/lib/hideme-gui/live-helper")


def decode_result(code, raw):
    if code in (126, 127):
        return "denied"
    try:
        if code != 0:
            raise ValueError
        return parse_reply(raw)
    except (ValueError, RecursionError):
        return "unavailable"


def main():
    args = sys.argv[1:]
    if os.geteuid() == 0 or not valid_args(args):
        print("Usage (normal user): hideme-gui-live status|disconnect|test-hold|connect free-us")
        return 2
    if not os.path.isfile(COMMAND[1]):
        print(MESSAGES["unavailable"])
        return 1
    try:
        # Do not kill a privileged operation on a client-side timeout; root
        # operations have bounded sub-steps. Authorization may await the user.
        result = subprocess.run((*COMMAND, *args), stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                cwd="/", check=False)
        code = decode_result(result.returncode, result.stdout)
    except OSError:
        code = "unavailable"
    print("[LIVE] " + MESSAGES[code])
    return 0 if code in ("connected", "stopped", "stopped_dns_verified", "hold_routed") else 1
