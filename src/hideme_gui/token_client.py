"""Explicit unprivileged token diagnostics. Never receives token contents."""
import json
import os
import subprocess
import sys

from .helper_client import PKEXEC_ERRORS

COMMAND = ("/usr/bin/pkexec", "/usr/lib/hideme-gui/token-helper")
MESSAGES = {
    "missing": "No token; anonymous initial issuance is not supported by this CLI.",
    "malformed": "Token file is empty or malformed; no anonymous replacement available.",
    "unsafe": "Token path or permissions are unsafe; nothing changed.",
    "present_unverified": "Token file present; server acceptance not verified.",
    "renewed": "Server issued a renewed token; VPN connection not verified.",
    "rejected": "Server rejected renewal (HTTP 401); existing token preserved.",
    "timeout": "Token renewal timed out; existing token preserved.",
    "failed": "Token operation failed; inspect configuration without sharing secrets.",
    "busy": "A live VPN operation or token refresh is in progress.",
    "service_not_idle": "Idle state or cleanup not confirmed. No renewal attempted.",
    "service_unavailable": "Protected backend unavailable; no renewal attempted.",
    "changed": "Token changed concurrently; replacement aborted.",
}


def parse_reply(raw):
    try:
        if len(raw) > 1024:
            raise ValueError
        obj = json.loads(raw)
        if (not isinstance(obj, dict) or set(obj) != {"version", "token_status"}
                or type(obj["version"]) is not int or obj["version"] != 1
                or not isinstance(obj["token_status"], str) or obj["token_status"] not in MESSAGES):
            raise ValueError
        return obj["token_status"]
    except (ValueError, RecursionError):
        return None


def main():
    args = sys.argv[1:]
    if os.geteuid() == 0 or args not in (["check"], ["refresh"]):
        print("Usage (normal user): hideme-gui-token check|refresh")
        return 2
    if not os.path.isfile(COMMAND[1]):
        print("Token helper unavailable")
        return 1
    try:
        result = subprocess.run((*COMMAND, args[0]), stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                cwd="/", timeout=180, check=False)
    except (OSError, subprocess.TimeoutExpired):
        print("Token helper unavailable or timed out")
        return 1
    if result.returncode in PKEXEC_ERRORS:
        print(PKEXEC_ERRORS[result.returncode].value)
        return 1
    code = parse_reply(result.stdout) if result.returncode == 0 else None
    if code is None:
        print("Invalid token helper response")
        return 1
    print(MESSAGES[code])
    return 0 if code in ("present_unverified", "renewed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
