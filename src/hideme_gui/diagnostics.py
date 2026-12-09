"""Explicit, read-only command-line diagnostic; not invoked by the GUI."""
import json
from .backend import BackendError
from .helper_client import request_status


def main():
    try:
        state = request_status()
    except BackendError as exc:
        print(exc.kind.value)
        return 1
    print(json.dumps({"state": state.code, "rx": state.rx, "tx": state.tx}))
    print("Service-reported status only; VPN protection not verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
