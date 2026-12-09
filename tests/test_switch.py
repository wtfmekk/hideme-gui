import subprocess
import unittest
from contextlib import ExitStack
from unittest.mock import patch, call

from hideme_gui import live_ops as o
from hideme_gui import live_protocol as p
from hideme_gui.live_client import decode_result

ACTIVE = ("active", "running", 12)
LINK = {"index": 15, "alias": "hideme-gui:test"}


class SwitchTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.info = stack.enter_context(patch.object(o, "unit_info", return_value=ACTIVE))
        self.request = stack.enter_context(patch.object(o, "request", return_value="connected"))
        self.dns = stack.enter_context(patch.object(o.dns_guard, "pending", side_effect=[True, False]))
        self.journal = stack.enter_context(patch.object(o.recovery, "read_private", return_value={"phase": "confirmed", "link": LINK}))
        self.link = stack.enter_context(patch.object(o.recovery, "link", return_value=LINK))
        self.pending = stack.enter_context(patch.object(o.recovery, "pending", return_value=False))
        self.snapshot = stack.enter_context(patch.object(o, "snapshot", return_value={"token": "present_unverified"}))
        self.cancel = stack.enter_context(patch.object(o, "cancel_requested", return_value=False))
        self.finish = stack.enter_context(patch.object(o, "finish_cleanup", return_value="stopped_dns_verified"))
        self.connect = stack.enter_context(patch.object(o, "connect", return_value="connected"))
        self.emit = stack.enter_context(patch.object(o, "emit_progress"))

    def test_switch_sequence(self):
        order = []
        self.finish.side_effect = lambda **kwargs: order.append("cleanup") or "stopped_dns_verified"
        self.connect.side_effect = lambda host: order.append(host) or "connected"
        self.assertEqual(o.switch("free-de"), "connected")
        self.assertEqual(order, ["cleanup", "free-de"])
        self.finish.assert_called_once_with(switching=True)
        self.assertEqual(self.emit.call_args_list, [call("switch_check"), call("switch_gap")])

    def test_invalid_host_does_not_touch_backend(self):
        self.assertEqual(o.switch("evil.com"), "blocked")
        self.info.assert_not_called()

    def test_inactive_backend_no_switch(self):
        self.info.return_value = ("inactive", "dead", 0)
        self.assertEqual(o.switch("free-de"), "recovery")
        self.finish.assert_not_called()

    def test_nonconnected_backend_no_switch(self):
        self.request.return_value = "routed"
        self.assertEqual(o.switch("free-de"), "recovery")
        self.finish.assert_not_called()

    def test_missing_baseline_no_switch(self):
        self.dns.side_effect = [False]
        self.assertEqual(o.switch("free-de"), "dns_recovery")
        self.finish.assert_not_called()

    def test_unconfirmed_journal_no_switch(self):
        self.journal.return_value = {"phase": "prepared"}
        self.assertEqual(o.switch("free-de"), "recovery")
        self.finish.assert_not_called()

    def test_wrong_interface_no_switch(self):
        self.link.return_value = None
        self.assertEqual(o.switch("free-de"), "recovery")
        self.finish.assert_not_called()

    def test_token_unavailable_keeps_old_session(self):
        self.snapshot.return_value = {"token": "missing"}
        self.assertEqual(o.switch("free-de"), "switch_token_missing")
        self.finish.assert_not_called()

    def test_changed_service_no_switch(self):
        self.info.side_effect = [ACTIVE, ("active", "running", 13)]
        self.assertEqual(o.switch("free-de"), "recovery")
        self.finish.assert_not_called()

    def test_cancel_before_disconnect(self):
        self.cancel.return_value = True
        self.assertEqual(o.switch("free-de"), "switch_cancelled_unchanged")
        self.finish.assert_not_called()
        self.connect.assert_not_called()

    def test_cancel_during_old_cleanup(self):
        self.cancel.side_effect = [False, True]
        self.assertEqual(o.switch("free-de"), "switch_cancelled_disconnected")
        self.finish.assert_called_once()
        self.connect.assert_not_called()

    def test_cleanup_uncertainty_blocks_new_connect(self):
        for result in ("recovery", "dns_recovery", "stopped"):
            self.dns.side_effect = [True]
            self.finish.return_value = result
            self.assertEqual(o.switch("free-de"), result if result != "stopped" else "recovery")
        self.connect.assert_not_called()

    def test_pending_journal_blocks_new_connect(self):
        self.pending.return_value = True
        self.assertEqual(o.switch("free-de"), "dns_recovery")
        self.connect.assert_not_called()

    def test_cancel_during_new_preflight(self):
        self.connect.return_value = "cancelled_before_start"
        self.assertEqual(o.switch("free-de"), "switch_cancelled_disconnected")

    def test_new_preflight_blocked_requires_recovery(self):
        self.connect.return_value = "blocked"
        self.assertEqual(o.switch("free-de"), "switch_new_blocked")

    def test_new_failure_without_dns_verification(self):
        self.connect.return_value = "failed_clean"
        self.assertEqual(o.switch("free-de"), "dns_recovery")

    def test_new_verified_failure_not_retried(self):
        self.connect.return_value = "failed_at_connect"
        self.assertEqual(o.switch("free-de"), "failed_at_connect")
        self.connect.assert_called_once_with("free-de")


class SwitchProtocolTests(unittest.TestCase):
    def test_allowlist(self):
        self.assertTrue(p.valid_args(["switch", "free-de"]))
        for args in (["switch"], ["switch", "evil.com"], ["switch", "free-de", "extra"]):
            self.assertFalse(p.valid_args(args))

    def test_results(self):
        for code in ("switch_cancelled_unchanged", "switch_cancelled_disconnected",
                     "switch_token_missing", "switch_new_blocked"):
            self.assertEqual(decode_result(0, ('{"version":1,"result":"'+code+'"}').encode()), code)

    def test_connection_action(self):
        self.assertEqual(p.connection_action("idle", False, False, None, "free-us"), "connect")
        self.assertEqual(p.connection_action("routes", False, False, "free-us", "free-de"), "switch")
        self.assertEqual(p.connection_action("routes", False, False, None, "free-de"), "switch")
        self.assertIsNone(p.connection_action("routes", False, False, "free-us", "free-us"))
        for state, busy, recovery in (("routes", True, False), ("routes", False, True),
                                      ("unknown", False, False), ("degraded", False, False)):
            self.assertIsNone(p.connection_action(state, busy, recovery, "free-us", "free-de"))

    @patch.object(o, "operation_lock")
    @patch.object(o, "switch", return_value="connected")
    def test_dispatch_uses_single_lock(self, switch, lock):
        self.assertEqual(o.dispatch(["switch", "free-de"]), "connected")
        lock.assert_called_once_with()
        switch.assert_called_once_with("free-de")

    @patch.object(o, "cleanup", return_value=True)
    @patch.object(o.dns_guard, "verify_and_clear", return_value="absent")
    @patch.object(o.recovery, "clear")
    def test_switch_cleanup_requires_dns_match(self, clear, dns, cleanup):
        self.assertEqual(o.finish_cleanup(switching=True), "dns_recovery")
        cleanup.assert_called_once_with(force_stop=False, allow_recovery=False)
        clear.assert_not_called()

    @patch.object(o, "cleanup", return_value=True)
    @patch.object(o.dns_guard, "verify_and_clear", return_value="match")
    @patch.object(o.recovery, "clear")
    def test_switch_cleanup_verified(self, clear, dns, cleanup):
        self.assertEqual(o.finish_cleanup(switching=True), "stopped_dns_verified")
        cleanup.assert_called_once_with(force_stop=False, allow_recovery=False)
        clear.assert_called_once()
