import json
import socketserver
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler
from pathlib import Path

from hideme_gui.backend import BackendError, ConnectionState, ErrorKind, parse_state, read_state
from hideme_gui.mock import MockBackend


class TransportTests(unittest.TestCase):
    def request(self, body, status=200):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/state":
                    self.send_error(404)
                    return
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, *args):
                pass
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "s.sock")
            with socketserver.UnixStreamServer(path, Handler) as server:
                thread = threading.Thread(target=server.handle_request, daemon=True)
                thread.start()
                try:
                    return read_state(path, timeout=1)
                finally:
                    thread.join(timeout=2)

    def test_clean(self):
        state = self.request(b'{"result":{"code":"clean"}}')
        self.assertEqual(state.phase, ConnectionState.DISCONNECTED)

    def test_connected_redacted(self):
        payload = {"result": {"code": "connected", "rx": 42, "tx": 12,
                              "sessionToken": "secret", "presharedKey": "secret"}}
        state = self.request(json.dumps(payload).encode())
        self.assertEqual((state.rx, state.tx), (42, 12))
        self.assertNotIn("secret", repr(state))

    def test_routed_not_connected(self):
        self.assertEqual(parse_state({"result": {"code": "routed"}}).phase,
                         ConnectionState.ROUTED)

    def test_unknown_code_redacted(self):
        self.assertEqual(parse_state({"result": {"code": "secret"}}).code, "unknown")

    def test_invalid_counters(self):
        state = parse_state({"result": {"code": "connected", "rx": True, "tx": -1}})
        self.assertIsNone(state.rx)
        self.assertIsNone(state.tx)

    def test_http_errors(self):
        for status, kind in [(401, ErrorKind.AUTH), (403, ErrorKind.PERMISSION),
                             (504, ErrorKind.TIMEOUT), (500, ErrorKind.REMOTE)]:
            with self.subTest(status=status), self.assertRaises(BackendError) as cm:
                self.request(b"secret", status)
            self.assertEqual(cm.exception.kind, kind)

    def test_bad_payloads(self):
        for body in (b"invalid", b"[]", b'{"result":{}}'):
            with self.subTest(body=body), self.assertRaises(BackendError) as cm:
                self.request(body)
            self.assertEqual(cm.exception.kind, ErrorKind.PROTOCOL)

    def test_remote_error_redacted(self):
        with self.assertRaises(BackendError) as cm:
            self.request(b'{"error":{"message":"secret"}}')
        self.assertEqual(cm.exception.kind, ErrorKind.REMOTE)
        self.assertNotIn("secret", str(cm.exception))

    def test_oversize(self):
        with self.assertRaises(BackendError) as cm:
            self.request(b"x" * 65537)
        self.assertEqual(cm.exception.kind, ErrorKind.PROTOCOL)

    def test_missing_socket(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(BackendError) as cm:
                read_state(str(Path(directory) / "missing"))
        self.assertEqual(cm.exception.kind, ErrorKind.UNAVAILABLE)


class MockTests(unittest.TestCase):
    def test_connect_disconnect(self):
        backend = MockBackend()
        token = backend.begin_connect("free-de")
        self.assertEqual(backend.phase, ConnectionState.CONNECTING)
        self.assertTrue(backend.finish_connect(token))
        self.assertEqual(backend.phase, ConnectionState.CONNECTED)
        token = backend.begin_disconnect()
        self.assertTrue(backend.finish_disconnect(token))
        self.assertEqual(backend.phase, ConnectionState.DISCONNECTED)
        self.assertIsNone(backend.server)

    def test_cancel_stale_callback(self):
        backend = MockBackend()
        old = backend.begin_connect("free-us")
        new = backend.begin_disconnect()
        self.assertFalse(backend.finish_connect(old))
        self.assertTrue(backend.finish_disconnect(new))
        self.assertEqual(backend.phase, ConnectionState.DISCONNECTED)

    def test_error_retry(self):
        backend = MockBackend()
        token = backend.begin_connect("free-de")
        backend.finish_connect(token, ErrorKind.AUTH)
        self.assertEqual(backend.phase, ConnectionState.ERROR)
        self.assertEqual(backend.error, ErrorKind.AUTH)
        token = backend.begin_connect("free-fr")
        self.assertTrue(backend.finish_connect(token))
        self.assertIsNone(backend.error)

    def test_invalid_server_and_transition(self):
        backend = MockBackend()
        with self.assertRaises(ValueError):
            backend.begin_connect("arbitrary-host")
        with self.assertRaises(BackendError):
            backend.begin_disconnect()
