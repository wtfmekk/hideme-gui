import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hideme_gui import token_ops
from hideme_gui.token_client import parse_reply

OLD = b"b2xk"
NEW = b"bmV3"


class TokenFileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "token"
        self.owner = os.getuid()

    def put(self, raw=OLD, mode=0o600):
        self.path.write_bytes(raw)
        self.path.chmod(mode)

    def read(self):
        return token_ops.read_token(self.path, self.owner, False)

    def test_missing(self):
        with self.assertRaises(token_ops.TokenProblem) as cm:
            self.read()
        self.assertEqual(cm.exception.code, "missing")

    def test_valid_format(self):
        self.put()
        self.assertEqual(self.read(), OLD)

    def test_invalid_and_empty(self):
        for raw in (b"", b"not base64!", b"x"*65537):
            self.put(raw)
            with self.assertRaises(token_ops.TokenProblem) as cm:
                self.read()
            self.assertEqual(cm.exception.code, "malformed")

    def test_unsafe_mode(self):
        self.put(mode=0o644)
        with self.assertRaises(token_ops.TokenProblem) as cm:
            self.read()
        self.assertEqual(cm.exception.code, "unsafe")

    def test_symlink(self):
        self.path.symlink_to("/dev/null")
        with self.assertRaises(token_ops.TokenProblem) as cm:
            self.read()
        self.assertEqual(cm.exception.code, "unsafe")

    def test_hardlink(self):
        self.put()
        os.link(self.path, self.path.with_name("alias"))
        with self.assertRaises(token_ops.TokenProblem) as cm:
            self.read()
        self.assertEqual(cm.exception.code, "unsafe")

    def test_fifo_does_not_block(self):
        os.mkfifo(self.path, 0o600)
        with self.assertRaises(token_ops.TokenProblem) as cm:
            self.read()
        self.assertEqual(cm.exception.code, "unsafe")

    def test_wrong_owner(self):
        self.put()
        with self.assertRaises(token_ops.TokenProblem):
            token_ops.read_token(self.path, self.owner+1, False)

    def test_unsafe_parent(self):
        self.put()
        # A world-writable /tmp ancestor is not an acceptable production path.
        with self.assertRaises(token_ops.TokenProblem):
            token_ops.read_token(self.path, self.owner, True)

    def invoke(self, fake):
        self.put()
        with patch.object(token_ops.subprocess, "run", side_effect=fake):
            return token_ops._renew_file(OLD, self.path, self.owner, False)

    def test_success_atomic_replace(self):
        def fake(cmd, **kwargs):
            stage = Path(cmd[cmd.index("-t")+1])
            self.assertEqual(stage.read_bytes(), OLD)
            self.assertEqual(stat.S_IMODE(stage.stat().st_mode), 0o600)
            self.assertEqual(cmd[-2:], ("token", "free.hideservers.net"))
            self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
            self.assertNotIn("secret", repr(cmd))
            stage.write_bytes(NEW)
            return subprocess.CompletedProcess(cmd, 0, stderr=("AcTo: Access-Token stored in "+str(stage)).encode())
        self.assertEqual(self.invoke(fake), "renewed")
        self.assertEqual(self.read(), NEW)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_zero_exit_without_marker(self):
        def fake(cmd, **kwargs):
            return subprocess.CompletedProcess(cmd, 0, stderr=b"unknown error")
        self.assertEqual(self.invoke(fake), "failed")
        self.assertEqual(self.read(), OLD)

    def test_401_preserves_old(self):
        def fake(cmd, **kwargs):
            return subprocess.CompletedProcess(cmd, 0, stderr=b"AcTo: [ERR] Access-Token request failed: bad HTTP status 401")
        self.assertEqual(self.invoke(fake), "rejected")
        self.assertEqual(self.read(), OLD)

    def test_timeout_preserves_old(self):
        def fake(cmd, **kwargs):
            raise subprocess.TimeoutExpired(cmd, 45)
        self.assertEqual(self.invoke(fake), "timeout")
        self.assertEqual(self.read(), OLD)

    def test_bad_new_token_preserves_old(self):
        def fake(cmd, **kwargs):
            stage = Path(cmd[cmd.index("-t")+1])
            stage.write_bytes(b"invalid!")
            return subprocess.CompletedProcess(cmd, 0, stderr=("AcTo: Access-Token stored in "+str(stage)).encode())
        self.assertEqual(self.invoke(fake), "failed")
        self.assertEqual(self.read(), OLD)

    def test_concurrent_change_preserved(self):
        def fake(cmd, **kwargs):
            stage = Path(cmd[cmd.index("-t")+1])
            stage.write_bytes(NEW)
            self.path.write_bytes(b"YWJj")
            return subprocess.CompletedProcess(cmd, 0, stderr=("AcTo: Access-Token stored in "+str(stage)).encode())
        self.assertEqual(self.invoke(fake), "changed")
        self.assertEqual(self.read(), b"YWJj")


class ProtocolTests(unittest.TestCase):
    def test_coarse_status(self):
        self.assertEqual(parse_reply(b'{"version":1,"token_status":"renewed"}'), "renewed")

    def test_reject_extra_and_unknown(self):
        for raw in (b'{"version":1,"token_status":"renewed","token":"secret"}',
                    b'{"version":1,"token_status":"secret"}', b'{"version":true,"token_status":"renewed"}',
                    b"x"*1025, b"invalid"):
            self.assertIsNone(parse_reply(raw))

    @patch.object(token_ops, "read_token", side_effect=token_ops.TokenProblem("missing"))
    def test_missing_readiness(self, read):
        self.assertEqual(token_ops.readiness(), "missing")

