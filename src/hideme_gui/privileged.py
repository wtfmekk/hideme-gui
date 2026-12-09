"""Experimental root-side status operation. No mutation or arbitrary input."""
import json
import os
from pathlib import Path
import stat
import sys

from .backend import BackendError, DEFAULT_SOCKET, ErrorKind, read_state

ERRORS = {
    ErrorKind.AUTH: "auth", ErrorKind.PERMISSION: "permission",
    ErrorKind.TIMEOUT: "timeout", ErrorKind.UNAVAILABLE: "unavailable",
    ErrorKind.PROTOCOL: "protocol", ErrorKind.REMOTE: "remote",
    ErrorKind.INVALID_STATE: "protocol",
}


def check_socket(path: str, owner: int = 0) -> None:
    """Require a private, non-symlink directory and an owned socket.
    
    Production calls use a constant path under the root-controlled /run.
    The owner parameter is for unprivileged unit tests, never CLI input.
    """
    path = Path(path)
    try:
        parent = path.parent.lstat()
        if (not stat.S_ISDIR(parent.st_mode) or parent.st_uid != owner
                or parent.st_mode & 0o077):
            raise BackendError(ErrorKind.PERMISSION)
        entry = path.lstat()
        if not stat.S_ISSOCK(entry.st_mode) or entry.st_uid != owner:
            raise BackendError(ErrorKind.PERMISSION)
    except PermissionError:
        raise BackendError(ErrorKind.PERMISSION) from None
    except OSError:
        raise BackendError(ErrorKind.UNAVAILABLE) from None


def authorized_invocation(euid: int, argv: list[str], caller: str | None) -> bool:
    # PolicyKit performs authorization before execution. PKEXEC_UID is only
    # a sanity check on the invocation, not an independent authorization proof.
    return (euid == 0 and not argv and isinstance(caller, str)
            and caller.isascii() and caller.isdecimal()
            and 0 < len(caller) <= 10 and 0 < int(caller) < 2**32 - 1)


def status_response() -> dict:
    try:
        check_socket(DEFAULT_SOCKET)
        state = read_state(DEFAULT_SOCKET)
        return {"version": 1, "state": {"code": state.code, "rx": state.rx, "tx": state.tx}}
    except BackendError as exc:
        return {"version": 1, "error": ERRORS[exc.kind]}
    except Exception:
        return {"version": 1, "error": "internal"}


def main() -> int:
    if not authorized_invocation(os.geteuid(), sys.argv[1:], os.environ.get("PKEXEC_UID")):
        # Do not disclose caller-supplied inputs.
        return 2
    print(json.dumps(status_response(), separators=(",", ":")))
    return 0
