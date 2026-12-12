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
        # Exercise a writable parent regardless of the host temporary directory.
        self.path.parent.chmod(0o770)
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


class CoordinationTests(unittest.TestCase):
    IDLE = b"LoadState=loaded\nActiveState=inactive\nSubState=dead\nMainPID=0\n"

    def setUp(self):
        from contextlib import ExitStack
        from types import SimpleNamespace
        from hideme_gui import privileged, live_ops

        self.live = live_ops
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.directory = root / "controller"
        stack.enter_context(patch.object(privileged, "LOCK_DIR", self.directory))
        self.original_paths = token_ops.PENDING
        self.paths = tuple(root / p.name for p in token_ops.PENDING)
        stack.enter_context(patch.object(token_ops, "PENDING", self.paths))
        # Use real independent flock descriptors. Only simulate root ownership
        # for the isolated lock directory and its lock file.
        lstat, fstat = Path.lstat, os.fstat

        def directory_info(path):
            info = lstat(path)
            if path == self.directory:
                return SimpleNamespace(st_uid=0, st_mode=info.st_mode)
            return info

        def lock_info(fd):
            info = fstat(fd)
            if info.st_ino == (self.directory / "operation.lock").stat().st_ino:
                return SimpleNamespace(st_uid=0, st_mode=info.st_mode, st_nlink=info.st_nlink)
            return info

        stack.enter_context(patch.object(Path, "lstat", directory_info))
        stack.enter_context(patch.object(os, "fstat", lock_info))
        self.run = stack.enter_context(patch.object(token_ops.subprocess, "run",
            return_value=subprocess.CompletedProcess([], 0, self.IDLE)))
        self.socket = stack.enter_context(patch.object(token_ops, "check_socket"))
        self.state = stack.enter_context(patch.object(token_ops, "read_state"))
        self.state.return_value.code = "clean"
        self.read = stack.enter_context(patch.object(token_ops, "read_token", return_value=OLD))
        self.rotate = stack.enter_context(patch.object(token_ops, "_renew_file", return_value="renewed"))

    def test_live_lock_rejects_refresh_before_any_service_or_token_access(self):
        with self.live.operation_lock():
            self.assertEqual(token_ops.renew(), "busy")
        self.run.assert_not_called()
        self.socket.assert_not_called()
        self.read.assert_not_called()
        self.rotate.assert_not_called()

    def test_refresh_blocks_live_dispatch_and_second_refresh_then_releases(self):
        def during_refresh(old, path):
            with patch.object(self.live, "explicit_disconnect") as disconnect:
                self.assertEqual(self.live.dispatch(["disconnect"]), "busy")
                disconnect.assert_not_called()
            self.assertEqual(token_ops.renew(), "busy")
            return "renewed"

        self.rotate.side_effect = during_refresh
        self.assertEqual(token_ops.renew(), "renewed")
        with self.live.operation_lock():
            pass
        self.rotate.assert_called_once_with(OLD, token_ops.TOKEN_PATH)
        self.socket.assert_called_once_with(token_ops.DEFAULT_SOCKET)

    def test_nonidle_or_malformed_unit_blocks_refresh(self):
        for reply in (b"", self.IDLE.replace(b"inactive", b"active"),
                      self.IDLE.replace(b"inactive", b"failed"),
                      self.IDLE.replace(b"dead", b"running"),
                      self.IDLE.replace(b"loaded", b"not-found"),
                      self.IDLE.replace(b"PID=0", b"PID=23"),
                      self.IDLE + b"MainPID=0\n"):
            self.run.return_value.stdout = reply
            self.assertEqual(token_ops.renew(), "service_not_idle")
        self.read.assert_not_called()
        self.rotate.assert_not_called()

    def test_unavailable_or_timed_out_unit_releases_lock(self):
        self.run.return_value.returncode = 1
        self.assertEqual(token_ops.renew(), "service_unavailable")
        self.run.side_effect = subprocess.TimeoutExpired([], 5)
        self.assertEqual(token_ops.renew(), "service_unavailable")
        self.read.assert_not_called()
        with self.live.operation_lock():
            pass

    def test_pending_cleanup_blocks_refresh(self):
        for path in self.paths:
            path.touch()
            self.assertEqual(token_ops.renew(), "service_not_idle")
            path.unlink()
        self.read.assert_not_called()

    def test_development_backend_must_also_be_clean(self):
        self.state.return_value.code = "connected"
        self.assertEqual(token_ops.renew(), "service_not_idle")
        self.read.assert_not_called()

    def test_untrusted_lock_directory_fails_closed(self):
        self.directory.mkdir(mode=0o755)
        self.directory.chmod(0o755)
        self.assertEqual(token_ops.renew(), "failed")
        self.run.assert_not_called()

    def test_marker_locations_match_live_controller(self):
        from hideme_gui import recovery, dns_guard, switch_guard
        self.assertEqual(self.original_paths, (recovery.JOURNAL, dns_guard.BASELINE, switch_guard.MARKER))
        self.assertEqual(token_ops.LOCK_DIR, recovery.JOURNAL.parent)
