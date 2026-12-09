"""Read-only development probe; no privileged control operations."""
import http.client
import json
import socket
from dataclasses import dataclass


@dataclass(frozen=True)
class State:
    code: str


class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, path: str, timeout: float = 5.0):
        super().__init__('localhost', timeout=timeout)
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


def read_state(path: str = '/run/hideme-dev/control.sock') -> State:
    """Return only a sanitized state code, not keys or raw response data."""
    conn = UnixHTTPConnection(path)
    try:
        conn.request('GET', '/state')
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError('State request failed')
        raw = response.read(65537)
        if len(raw) > 65536:
            raise ValueError('State response too large')
        payload = json.loads(raw)
        code = payload['result']['code']
        if not isinstance(code, str) or len(code) > 64 or not code.isascii() or not code.isidentifier():
            raise ValueError('Invalid state code')
        return State(code)
    finally:
        conn.close()
