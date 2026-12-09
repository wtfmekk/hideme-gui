import os
import stat
import subprocess
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch, call

from hideme_gui import live_ops as o
from hideme_gui import live_protocol as p
from hideme_gui.live_client import decode_result

STOPPED = ("inactive", "dead", 0)
CLEAR = {"token": "present_unverified", "checks": dict.fromkeys(o.KEYS, "clear")}


class CancelTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.ctl = stack.enter_context(patch.object(o, "systemctl", return_value=subprocess.CompletedProcess([], 0)))
        self.info = stack.enter_context(patch.object(o, "unit_info", return_value=STOPPED))
        self.snapshot = stack.enter_context(patch.object(o, "snapshot", return_value=CLEAR))
        self.prepare = stack.enter_context(patch.object(o.dns_guard, "prepare", return_value=True))
        self.pending = stack.enter_context(patch.object(o.dns_guard, "pending", return_value=False))
        self.verify = stack.enter_context(patch.object(o.dns_guard, "verify_and_clear", return_value="match"))
        self.journal = stack.enter_context(patch.object(o.recovery, "prepare", return_value=True))
        self.journal_pending = stack.enter_context(patch.object(o.recovery, "pending", return_value=False))
        self.confirm = stack.enter_context(patch.object(o.recovery, "confirm"))
        self.clear = stack.enter_context(patch.object(o.recovery, "clear"))
        self.cleanup = stack.enter_context(patch.object(o, "cleanup", return_value=True))
        self.request = stack.enter_context(patch.object(o, "request", side_effect=["clean", True, "connected", "connected"]))
        self.cancel = stack.enter_context(patch.object(o, "cancel_requested", return_value=False))
        self.emit = stack.enter_context(patch.object(o, "emit_progress"))

    def test_cancel_before_network_changes(self):
        self.cancel.return_value = True
        self.assertEqual(o.connect("free-us"), "cancelled_before_start")
        self.prepare.assert_not_called()
        self.ctl.assert_not_called()
        self.cleanup.assert_not_called()

    def test_cancel_before_start_does_not_clear_pending_baseline(self):
        self.cancel.return_value = True
        self.pending.return_value = True
        self.assertEqual(o.connect("free-us"), "dns_recovery")
        self.clear.assert_not_called()
        self.cleanup.assert_not_called()

    def test_cancel_during_journal_preparation(self):
        self.cancel.side_effect = [False, True]
        self.assertEqual(o.connect("free-us"), "cancelled_dns_verified")
        self.journal.assert_called_once()
        self.ctl.assert_not_called()
        self.cleanup.assert_called_once_with(force_stop=True, allow_recovery=False)
        self.clear.assert_called_once()

    def test_cancel_after_backend_start(self):
        self.cancel.side_effect = [False, False, True]
        self.assertEqual(o.connect("free-us"), "cancelled_dns_verified")
        self.ctl.assert_called_once_with("start", timeout=20)
        self.request.assert_not_called()
        self.cleanup.assert_called_once_with(force_stop=True, allow_recovery=False)

    def test_cancel_after_configure_never_calls_connect(self):
        self.cancel.side_effect = [False, False, False, False, True]
        self.assertEqual(o.connect("free-us"), "cancelled_dns_verified")
        self.assertEqual(self.request.call_args_list, [call("state"), call("configure", "free-us")])

    def test_cancel_during_backend_connect_waits_for_return(self):
        self.cancel.side_effect = [False, False, False, False, False, True]
        self.assertEqual(o.connect("free-us"), "cancelled_dns_verified")
        self.assertEqual(self.request.call_args_list, [call("state"), call("configure", "free-us"), call("connect")])
        self.confirm.assert_not_called()
        self.cleanup.assert_called_once_with(force_stop=True, allow_recovery=False)
        self.assertIn(call("cancel_cleanup"), self.emit.call_args_list)

    def test_cancel_after_journal_confirmation(self):
        self.cancel.side_effect = [False] * 7 + [True]
        self.assertEqual(o.connect("free-us"), "cancelled_dns_verified")
        self.confirm.assert_called_once_with(o.unit_info)
        self.cleanup.assert_called_once_with(force_stop=True, allow_recovery=False)

    def test_unverified_cleanup_retains_recovery(self):
        self.cancel.side_effect = [False, True]
        self.cleanup.return_value = False
        self.assertEqual(o.connect("free-us"), "recovery")
        self.verify.assert_not_called()
        self.clear.assert_not_called()

    def test_unverified_dns_is_not_cancelled_success(self):
        for result in ("mismatch", "absent", "unknown"):
            self.cancel.side_effect = [False, True]
            self.verify.return_value = result
            self.assertEqual(o.connect("free-us"), "dns_recovery")
        self.clear.assert_not_called()

    def test_normal_connection_unchanged(self):
        self.assertEqual(o.connect("free-us"), "connected")
        self.cleanup.assert_not_called()

    def test_cancel_results_are_allowlisted(self):
        for code in p.CANCEL_RESULTS:
            self.assertEqual(decode_result(0, ('{"version":1,"result":"'+code+'"}').encode()), code)


class CancelPipeTests(unittest.TestCase):
    def check_pipe(self, payload, close_writer=False):
        read_fd, write_fd = os.pipe()
        try:
            if payload:
                os.write(write_fd, payload)
            if close_writer:
                os.close(write_fd)
                write_fd = None
            # Use a real pipe without replacing process stdin.
            with patch.object(o, "_cancel_enabled", True), \
                 patch.object(o.os, "fstat", return_value=SimpleNamespace(st_mode=stat.S_IFIFO)), \
                 patch.object(o.select, "select", wraps=lambda r,w,x,t: self.real_select([read_fd],w,x,t)), \
                 patch.object(o.os, "read", side_effect=lambda fd,n: self.real_read(read_fd,n)):
                first = o.cancel_requested()
                enabled = o._cancel_enabled
                second = o.cancel_requested()
                return first, enabled, second
        finally:
            os.close(read_fd)
            if write_fd is not None:
                os.close(write_fd)

    def setUp(self):
        self.real_read = os.read
        self.real_select = o.select.select

    def test_one_byte_is_single_request(self):
        self.assertEqual(self.check_pipe(p.CANCEL_BYTE), (True, False, False))

    def test_eof_is_not_cancel(self):
        self.assertEqual(self.check_pipe(b"", close_writer=True), (False, False, False))

    def test_unexpected_byte_is_not_cancel(self):
        self.assertEqual(self.check_pipe(b"X"), (False, False, False))

    def test_empty_open_pipe_nonblocking(self):
        self.assertEqual(self.check_pipe(b""), (False, True, False))

    @patch.object(o, "_cancel_enabled", True)
    @patch.object(o.os, "fstat", return_value=SimpleNamespace(st_mode=stat.S_IFREG))
    @patch.object(o.os, "read")
    def test_regular_file_never_read(self, read, info):
        self.assertFalse(o.cancel_requested())
        read.assert_not_called()


class CancelControlTests(unittest.TestCase):
    def test_only_after_real_stage_and_only_once(self):
        control = p.CancelControl()
        self.assertFalse(control.request())
        control.observe("preflight")
        self.assertTrue(control.request())
        self.assertFalse(control.request())
        control.observe("connect")
        self.assertFalse(control.available)
        control.reset()
        self.assertFalse(control.requested)

    def test_rollback_and_cleanup_disable_cancel(self):
        for stage in ("rollback", "shutdown", "cancel_cleanup", "verify_routes", "verify_dns", "recover"):
            control = p.CancelControl()
            control.observe("connect")
            control.observe(stage)
            self.assertFalse(control.available)
