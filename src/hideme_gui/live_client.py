"""Explicit unprivileged controller client; sanitized local results only."""
import os
import subprocess
import selectors
import sys

from .helper_client import PKEXEC_ERRORS, AUTH_MESSAGES
from .live_protocol import valid_args, parse_reply, MESSAGES as REPLIES, PROGRESS_MESSAGES, ProgressReader, SWITCH_WARNING

MESSAGES = {**REPLIES, **AUTH_MESSAGES}
COMMAND = ("/usr/bin/pkexec", "/usr/lib/hideme-gui/live-helper")


def decode_result(code, raw, *, started=False):
    if code in PKEXEC_ERRORS:
        return "unavailable" if started else PKEXEC_ERRORS[code].name.lower()
    try:
        if code != 0:
            raise ValueError
        return parse_reply(raw)
    except (ValueError, RecursionError):
        return "unavailable"


def run_with_progress(args, on_stage):
    # Read both streams as the helper runs, with bounded retained data.
    # Do not terminate a privileged operation because a client timer expires.
    reader = ProgressReader()
    raw = bytearray()
    started = False
    with subprocess.Popen((*COMMAND, *args), stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          cwd="/") as child:
        with selectors.DefaultSelector() as selector:
            selector.register(child.stdout, selectors.EVENT_READ, "result")
            selector.register(child.stderr, selectors.EVENT_READ, "progress")
            while selector.get_map():
                for key, _ in selector.select():
                    chunk = os.read(key.fd, 4096)
                    if not chunk:
                        selector.unregister(key.fileobj)
                    elif key.data == "result":
                        # Keep one excess byte so oversized replies fail decoding.
                        raw.extend(chunk[:max(0, 1025 - len(raw))])
                    else:
                        for stage in reader.feed(chunk):
                            started = True
                            on_stage(stage)
        return decode_result(child.wait(), bytes(raw), started=started)


def main():
    args = sys.argv[1:]
    if os.geteuid() == 0 or not valid_args(args):
        print("Usage (normal user): hideme-gui-live status|disconnect|test-hold|connect free-us|switch free-us")
        return 2
    if not os.path.isfile(COMMAND[1]):
        print(MESSAGES["unavailable"])
        return 1
    try:
        if args[0] == "switch":
            print("[LIVE] Warning: " + SWITCH_WARNING.rsplit(" Continue switching?", 1)[0], flush=True)
        print("[LIVE] Awaiting administrator authorization…", flush=True)
        code = run_with_progress(args, lambda stage: print(
            "[LIVE] " + PROGRESS_MESSAGES[stage], flush=True))
    except OSError:
        code = "unavailable"
    print("[LIVE] " + MESSAGES[code])
    return 0 if code in ("connected", "stopped", "stopped_dns_verified", "hold_routed") else 1
