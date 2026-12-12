"""Local read-only hide.me transport. Never expose raw API responses."""
import http.client
import json
import socket
from dataclasses import dataclass
from enum import Enum

DEFAULT_SOCKET = "/run/hideme-dev/control.sock"
MAX_RESPONSE = 65536


class ErrorKind(str, Enum):
    AUTH = "Authentication rejected"
    PERMISSION = "Service access denied"
    DISMISSED = "Administrator authorization dismissed."
    AUTHORIZATION_FAILED = "Administrator authorization or helper launch failed."
    TIMEOUT = "Service request timed out"
    UNAVAILABLE = "Service unavailable"
    PROTOCOL = "Invalid service response"
    REMOTE = "Service request failed"
    INVALID_STATE = "Invalid connection transition"


class BackendError(RuntimeError):
    def __init__(self, kind: ErrorKind):
        self.kind = kind
        super().__init__(kind.value)


class ConnectionState(str, Enum):
    DISCONNECTED = "disconnected"
    ROUTED = "routed"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    DISCONNECTING = "disconnecting"
    ERROR = "error"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class State:
    code: str
    rx: int | None = None
    tx: int | None = None

    @property
    def phase(self) -> ConnectionState:
        return {
            "clean": ConnectionState.DISCONNECTED,
            "routed": ConnectionState.ROUTED,
            "connected": ConnectionState.CONNECTED,
        }.get(self.code, ConnectionState.UNKNOWN)


class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, path: str, timeout: float = 5.0):
        super().__init__("localhost", timeout=timeout)
        self.path = path

    def connect(self):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.settimeout(self.timeout)
            sock.connect(self.path)
        except BaseException:
            sock.close()
            raise
        self.sock = sock


def _counter(value):
    return value if type(value) is int and 0 <= value < 2**64 else None


def parse_state(payload: object) -> State:
    """Accept known states and numeric counters only; discard sensitive fields."""
    if not isinstance(payload, dict):
        raise BackendError(ErrorKind.PROTOCOL)
    if "error" in payload:
        raise BackendError(ErrorKind.REMOTE)
    result = payload.get("result")
    if not isinstance(result, dict) or not isinstance(result.get("code"), str):
        raise BackendError(ErrorKind.PROTOCOL)
    code = result["code"]
    if code not in ("clean", "routed", "connected"):
        return State("unknown")
    return State(code, _counter(result.get("rx")), _counter(result.get("tx")))


def read_state(path: str = DEFAULT_SOCKET, timeout: float = 5.0) -> State:
    """Only GET /state. For a protected development socket, access is root-only."""
    conn = UnixHTTPConnection(path, timeout)
    try:
        conn.request("GET", "/state", headers={"Connection": "close"})
        response = conn.getresponse()
        if response.status != 200:
            kind = {
                401: ErrorKind.AUTH, 403: ErrorKind.PERMISSION,
                408: ErrorKind.TIMEOUT, 504: ErrorKind.TIMEOUT,
            }.get(response.status, ErrorKind.REMOTE)
            raise BackendError(kind)
        raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise BackendError(ErrorKind.PROTOCOL)
        return parse_state(json.loads(raw))
    except TimeoutError:
        raise BackendError(ErrorKind.TIMEOUT) from None
    except PermissionError:
        raise BackendError(ErrorKind.PERMISSION) from None
    except (OSError, http.client.HTTPException):
        raise BackendError(ErrorKind.UNAVAILABLE) from None
    except (ValueError, UnicodeError, RecursionError):
        raise BackendError(ErrorKind.PROTOCOL) from None
    finally:
        conn.close()
