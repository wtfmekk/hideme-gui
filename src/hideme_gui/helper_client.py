"""Unprivileged client for the proposed fixed-path PolicyKit status helper."""
import json
import os
import subprocess

from .backend import BackendError, ErrorKind, State, parse_state

COMMAND = ("/usr/bin/pkexec", "/usr/lib/hideme-gui/status-helper")
MAX_REPLY = 1024
# Local process outcomes, separate from the helper reply schema.
PKEXEC_ERRORS = {126: ErrorKind.DISMISSED, 127: ErrorKind.AUTHORIZATION_FAILED}
AUTH_MESSAGES = {kind.name.lower(): kind.value for kind in PKEXEC_ERRORS.values()}
ERRORS = {
    "auth": ErrorKind.AUTH, "permission": ErrorKind.PERMISSION,
    "timeout": ErrorKind.TIMEOUT, "unavailable": ErrorKind.UNAVAILABLE,
    "protocol": ErrorKind.PROTOCOL, "remote": ErrorKind.REMOTE,
    "internal": ErrorKind.REMOTE,
}


def parse_reply(raw: bytes) -> State:
    if len(raw) > MAX_REPLY:
        raise BackendError(ErrorKind.PROTOCOL)
    try:
        obj = json.loads(raw)
    except (ValueError, RecursionError):
        raise BackendError(ErrorKind.PROTOCOL) from None
    if not isinstance(obj, dict) or type(obj.get("version")) is not int or obj["version"] != 1:
        raise BackendError(ErrorKind.PROTOCOL)
    if set(obj) == {"version", "error"}:
        code = obj["error"]
        if not isinstance(code, str) or code not in ERRORS:
            raise BackendError(ErrorKind.PROTOCOL)
        raise BackendError(ERRORS[code])
    if set(obj) != {"version", "state"} or not isinstance(obj["state"], dict):
        raise BackendError(ErrorKind.PROTOCOL)
    state = obj["state"]
    if set(state) != {"code", "rx", "tx"} or state["code"] not in ("clean", "routed", "connected", "unknown"):
        raise BackendError(ErrorKind.PROTOCOL)
    for key in ("rx", "tx"):
        value = state[key]
        if value is not None and (type(value) is not int or not 0 <= value < 2**64):
            raise BackendError(ErrorKind.PROTOCOL)
    return parse_state({"result": state})


def request_status() -> State:
    """Explicit user action only. May prompt for administrator authentication."""
    if os.geteuid() == 0:
        raise BackendError(ErrorKind.PERMISSION)
    # Do not invoke pkexec unless a packaged helper is present.
    if not os.path.isfile(COMMAND[1]):
        raise BackendError(ErrorKind.UNAVAILABLE)
    try:
        result = subprocess.run(COMMAND, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                cwd="/", timeout=120, check=False)
    except TimeoutError:
        raise BackendError(ErrorKind.TIMEOUT) from None
    except subprocess.TimeoutExpired:
        raise BackendError(ErrorKind.TIMEOUT) from None
    except OSError:
        raise BackendError(ErrorKind.UNAVAILABLE) from None
    if result.returncode in PKEXEC_ERRORS:
        raise BackendError(PKEXEC_ERRORS[result.returncode])
    if result.returncode != 0:
        raise BackendError(ErrorKind.REMOTE)
    return parse_reply(result.stdout)
