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
        self.lab = stack.enter_context(patch.object(o.switch_guard, "lab_enabled", return_value=True))
        self.marked = stack.enter_context(patch.object(o.switch_guard, "marked_transport", return_value=True))
        self.ensure = stack.enter_context(patch.object(o.switch_guard, "ensure", return_value=True))
        self.verified = stack.enter_context(patch.object(o.switch_guard, "verified", return_value=True))
        self.guard_pending = stack.enter_context(patch.object(o.switch_guard, "pending", return_value=True))
        self.release = stack.enter_context(patch.object(o.switch_guard, "release", return_value=True))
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
        self.ensure.side_effect = lambda: order.append("guard") or True
        self.finish.side_effect = lambda **kwargs: order.append("cleanup") or "stopped_dns_verified"
        self.connect.side_effect = lambda host: order.append(host) or "connected"
        self.assertEqual(o.switch("free-de"), "connected")
        self.assertEqual(order, ["guard", "cleanup", "free-de"])
        self.release.assert_not_called()
        self.finish.assert_called_once_with(switching=True)
        self.assertEqual(self.emit.call_args_list, [call("switch_check"), call("switch_guard"),
                                                    call("switch_gap"), call("switch_guard_retained")])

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
        self.cancel.side_effect = [False, False, True]
        self.assertEqual(o.switch("free-de"), "switch_cancelled_held")
        self.finish.assert_called_once()
        self.connect.assert_not_called()

    def test_cleanup_uncertainty_blocks_new_connect(self):
        for result in ("recovery", "dns_recovery", "stopped"):
            self.dns.side_effect = [True]
            self.finish.return_value = result
            self.assertEqual(o.switch("free-de"), "switch_guard_recovery")
        self.connect.assert_not_called()

    def test_pending_journal_blocks_new_connect(self):
        self.pending.return_value = True
        self.assertEqual(o.switch("free-de"), "switch_guard_recovery")
        self.connect.assert_not_called()

    def test_cancel_during_new_preflight(self):
        self.connect.return_value = "cancelled_before_start"
        self.assertEqual(o.switch("free-de"), "switch_cancelled_held")

    def test_new_preflight_blocked_requires_recovery(self):
        self.connect.return_value = "blocked"
        self.assertEqual(o.switch("free-de"), "switch_guard_recovery")

    def test_new_failure_without_dns_verification(self):
        self.connect.return_value = "failed_clean"
        self.assertEqual(o.switch("free-de"), "switch_guard_recovery")

    def test_new_verified_failure_not_retried(self):
        self.connect.return_value = "failed_at_connect"
        self.assertEqual(o.switch("free-de"), "switch_failed_held")
        self.release.assert_not_called()
        self.connect.assert_called_once_with("free-de")


    def test_default_lab_disabled(self):
        self.lab.return_value = False
        self.assertEqual(o.switch("free-de"), "switch_lab_required")
        self.info.assert_not_called()
        self.ensure.assert_not_called()
        self.finish.assert_not_called()

    def test_unmarked_transport_never_tears_down(self):
        self.marked.return_value = False
        self.guard_pending.return_value = False
        self.assertEqual(o.switch("free-de"), "switch_guard_unavailable")
        self.ensure.assert_not_called()
        self.finish.assert_not_called()

    def test_guard_apply_failure_never_tears_down(self):
        self.ensure.return_value = False
        self.assertEqual(o.switch("free-de"), "switch_guard_recovery")
        self.finish.assert_not_called()
        self.release.assert_not_called()

    def test_guard_lost_before_teardown(self):
        self.verified.return_value = False
        self.assertEqual(o.switch("free-de"), "switch_guard_recovery")
        self.finish.assert_not_called()

    def test_guard_lost_in_gap_no_new_connect(self):
        self.verified.side_effect = [True, False]
        self.assertEqual(o.switch("free-de"), "switch_guard_recovery")
        self.connect.assert_not_called()

    def test_guard_lost_after_connect_no_success_claim(self):
        self.verified.side_effect = [True, True, False]
        self.assertEqual(o.switch("free-de"), "switch_guard_recovery")
        self.release.assert_not_called()

    def test_cancel_after_guard_install_before_teardown(self):
        self.cancel.side_effect = [False, True]
        self.assertEqual(o.switch("free-de"), "switch_cancelled_unchanged")
        self.finish.assert_not_called()
        self.release.assert_not_called()

    def test_cancel_during_new_connect_retains_guard(self):
        self.connect.return_value = "cancelled_dns_verified"
        self.assertEqual(o.switch("free-de"), "switch_cancelled_held")
        self.release.assert_not_called()

    def test_new_transport_not_marked(self):
        self.marked.side_effect = [True, False]
        self.assertEqual(o.switch("free-de"), "switch_guard_recovery")
        self.release.assert_not_called()

    def test_explicit_disconnect_releases_after_cleanup(self):
        self.dns.side_effect = [False]
        self.info.return_value = ("inactive", "dead", 0)
        self.snapshot.return_value = {"checks": dict.fromkeys(o.KEYS, "clear")}
        self.assertEqual(o.explicit_disconnect(), "stopped_dns_verified")
        self.release.assert_called_once_with()

    def test_explicit_disconnect_cleanup_failure_retains_guard(self):
        self.finish.return_value = "dns_recovery"
        self.assertEqual(o.explicit_disconnect(), "switch_guard_recovery")
        self.release.assert_not_called()

    def test_explicit_disconnect_release_failure(self):
        self.dns.side_effect = [False]
        self.info.return_value = ("inactive", "dead", 0)
        self.snapshot.return_value = {"checks": dict.fromkeys(o.KEYS, "clear")}
        self.release.return_value = False
        self.assertEqual(o.explicit_disconnect(), "switch_guard_recovery")

    @patch.object(o, "operation_lock")
    def test_ordinary_connect_blocked_by_guard_marker(self, lock):
        self.assertEqual(o.dispatch(["connect", "free-us"]), "switch_guard_recovery")
        self.connect.assert_not_called()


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
