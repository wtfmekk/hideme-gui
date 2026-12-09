"""Deterministic, offline connection state machine."""
from .backend import BackendError, ConnectionState, ErrorKind

FREE_SERVERS = (
    ("Finland", "free-fi"), ("France", "free-fr"), ("Germany", "free-de"),
    ("Netherlands", "free-nl"), ("Switzerland", "free-ch"),
    ("United Kingdom", "free-uk"), ("United States", "free-us"),
)


class MockBackend:
    """No network calls, credentials or privileged operations."""
    def __init__(self):
        self.phase = ConnectionState.DISCONNECTED
        self.server = None
        self.error = None
        self._generation = 0

    def begin_connect(self, server: str) -> int:
        if self.phase not in (ConnectionState.DISCONNECTED, ConnectionState.ERROR):
            raise BackendError(ErrorKind.INVALID_STATE)
        if server not in {host for _, host in FREE_SERVERS}:
            raise ValueError("Unknown mock server")
        self._generation += 1
        self.server = server
        self.error = None
        self.phase = ConnectionState.CONNECTING
        return self._generation

    def finish_connect(self, generation: int, error: ErrorKind | None = None) -> bool:
        if generation != self._generation or self.phase != ConnectionState.CONNECTING:
            return False
        self.error = error
        self.phase = ConnectionState.ERROR if error else ConnectionState.CONNECTED
        if error:
            self.server = None
        return True

    def begin_disconnect(self) -> int:
        if self.phase not in (ConnectionState.CONNECTED, ConnectionState.CONNECTING):
            raise BackendError(ErrorKind.INVALID_STATE)
        self._generation += 1
        self.phase = ConnectionState.DISCONNECTING
        return self._generation

    def finish_disconnect(self, generation: int) -> bool:
        if generation != self._generation or self.phase != ConnectionState.DISCONNECTING:
            return False
        self.phase = ConnectionState.DISCONNECTED
        self.server = None
        self.error = None
        return True
