import json
import subprocess
import unittest
from unittest.mock import patch

from hideme_gui import live_ops as o
from hideme_gui import live_protocol as p
from hideme_gui.live_client import decode_result
from hideme_gui.preflight import KEYS

STOPPED = ("inactive", "dead", 0)
ACTIVE = ("active", "running", 123)
CLEAR = {"token": "present_unverified", "checks": dict.fromkeys(KEYS, "clear")}


class LiveTests(unittest.TestCase):
    def setUp(self):
        for name, value in (("prepare", True), ("pending", False), ("verify_and_clear", "absent")):
            mocked = patch.object(o.dns_guard, name, return_value=value)
            mocked.start()
            self.addCleanup(mocked.stop)
        for name, value in (("pending", False), ("prepare", True), ("confirm", None),
                            ("clear", None), ("restore_dns_if_confirmed", False), ("recover", False)):
            mocked = patch.object(o.recovery, name, return_value=value)
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_allowlist(self):
        for args in ([], ["connect"], ["connect", "evil.com"], ["disconnect", "free-us"],
                     ["connect", "--help"], ["status", "extra"]):
            self.assertFalse(p.valid_args(args))
        self.assertTrue(p.valid_args(["connect", "free-us"]))
        self.assertTrue(p.valid_args(["disconnect"]))

    @patch.object(o, "unit_info", return_value=ACTIVE)
    @patch.object(o, "systemctl")
    def test_existing_unit_blocks(self, ctl, info):
        self.assertEqual(o.connect("free-us"), "blocked")
        ctl.assert_not_called()

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value={"token": "missing", "checks": CLEAR["checks"]})
    @patch.object(o, "systemctl")
    def test_missing_token_blocks(self, ctl, snap, info):
        self.assertEqual(o.connect("free-us"), "blocked")
        ctl.assert_not_called()

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value={"token": "present_unverified", "checks": dict(CLEAR["checks"], ipv4_routes="conflict")})
    @patch.object(o, "systemctl")
    def test_route_conflict_blocks(self, ctl, snap, info):
        self.assertEqual(o.connect("free-us"), "blocked")
        ctl.assert_not_called()

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value=CLEAR)
    @patch.object(o, "systemctl", return_value=subprocess.CompletedProcess([], 0))
    @patch.object(o, "request", side_effect=["clean", True, "connected", "connected"])
    def test_connection_sequence(self, request, ctl, snap, info):
        self.assertEqual(o.connect("free-us"), "connected")
        self.assertEqual([x.args for x in request.call_args_list],
                         [("state",), ("configure", "free-us"), ("connect",), ("state",)])
        ctl.assert_called_once_with("start", timeout=20)

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value=CLEAR)
    @patch.object(o, "systemctl", side_effect=subprocess.TimeoutExpired([], 20))
    @patch.object(o, "cleanup", return_value=True)
    def test_start_timeout_cleanup(self, cleanup, ctl, snap, info):
        self.assertEqual(o.connect("free-us"), "failed_clean")
        cleanup.assert_called_once_with(force_stop=True, allow_recovery=False)

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value=CLEAR)
    @patch.object(o, "systemctl", return_value=subprocess.CompletedProcess([], 0))
    @patch.object(o, "request", side_effect=TimeoutError)
    @patch.object(o, "cleanup", return_value=False)
    def test_unknown_cleanup(self, cleanup, req, ctl, snap, info):
        self.assertEqual(o.connect("free-us"), "recovery")

    @patch.object(o, "unit_info", side_effect=[ACTIVE, STOPPED])
    @patch.object(o, "request", side_effect=TimeoutError)
    @patch.object(o, "systemctl", return_value=subprocess.CompletedProcess([], 0))
    @patch.object(o, "snapshot", return_value=CLEAR)
    def test_destroy_timeout_stops_own_unit(self, snap, ctl, req, info):
        self.assertTrue(o.cleanup())
        ctl.assert_called_once_with("stop", timeout=85)
        req.assert_called_once_with("destroy")

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value={"token": "present_unverified", "checks": dict(CLEAR["checks"], ipv6_rules="unknown")})
    @patch.object(o, "systemctl")
    def test_cleanup_requires_kernel_checks(self, ctl, snap, info):
        self.assertFalse(o.cleanup())
        ctl.assert_not_called()

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value=CLEAR)
    def test_status_stopped(self, snap, info):
        self.assertEqual(o.status(), "stopped")

    @patch.object(o, "unit_info")
    def test_request_rejects_arbitrary_path(self, info):
        with self.assertRaises(ValueError):
            o.request("token")
        with self.assertRaises(ValueError):
            o.request("configure", "evil.com")
        info.assert_not_called()

    @patch.object(o, "dispatch")
    @patch.object(o.os, "geteuid", return_value=1000)
    @patch.object(o.sys, "argv", ["live-helper", "connect", "free-us"])
    def test_nonroot_denied(self, uid, dispatch):
        self.assertEqual(o.main(), 2)
        dispatch.assert_not_called()

    def test_sanitized_reply(self):
        self.assertEqual(decode_result(0, b'{"version":1,"result":"connected"}'), "connected")
        self.assertEqual(decode_result(126, b"secret"), "dismissed")
        self.assertEqual(decode_result(0, b'{"version":1,"result":"connected","token":"secret"}'), "unavailable")
        self.assertEqual(decode_result(0, b'{"version":1,"result":"secret"}'), "unavailable")

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "systemctl", return_value=subprocess.CompletedProcess([], 0))
    @patch.object(o, "snapshot", return_value=CLEAR)
    def test_pending_start_reconciled_even_if_unit_appears_stopped(self, snap, ctl, info):
        self.assertTrue(o.cleanup(force_stop=True))
        ctl.assert_called_once_with("stop", timeout=85)

    @patch.object(o, "cleanup", return_value=True)
    def test_dns_mismatch_blocks(self, cleanup):
        o.dns_guard.verify_and_clear.return_value = "mismatch"
        self.assertEqual(o.finish_cleanup(), "dns_recovery")

    @patch.object(o, "cleanup", return_value=True)
    def test_dns_match_verified(self, cleanup):
        o.dns_guard.verify_and_clear.return_value = "match"
        self.assertEqual(o.finish_cleanup(), "stopped_dns_verified")
        self.assertEqual(o.finish_cleanup(failed=True), "failed_dns_verified")

    @patch.object(o, "cleanup", return_value=False)
    def test_dns_not_cleared_if_routes_uncertain(self, cleanup):
        self.assertEqual(o.finish_cleanup(), "recovery")
        o.dns_guard.verify_and_clear.assert_not_called()

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value=CLEAR)
    @patch.object(o, "systemctl")
    def test_pending_dns_blocks_start(self, ctl, snap, info):
        o.dns_guard.prepare.return_value = False
        self.assertEqual(o.connect("free-us"), "dns_recovery")
        ctl.assert_not_called()

    @patch.object(o, "unit_info", return_value=ACTIVE)
    @patch.object(o, "request", return_value="clean")
    @patch.object(o, "systemctl", return_value=subprocess.CompletedProcess([], 1))
    def test_stop_failure_not_clean(self, ctl, req, info):
        self.assertFalse(o.cleanup())

    @patch.object(o, "unit_info", side_effect=[("failed", "failed", 0), ("failed", "failed", 0), STOPPED])
    @patch.object(o, "systemctl", return_value=subprocess.CompletedProcess([], 0))
    @patch.object(o, "snapshot", return_value=CLEAR)
    def test_reset_failed_only_after_clear(self, snap, ctl, info):
        self.assertTrue(o.cleanup())
        ctl.assert_called_once_with("reset-failed")

    def test_hold_allowlist(self):
        self.assertTrue(p.valid_args(["test-hold"]))
        self.assertFalse(p.valid_args(["test-hold", "free-us"]))

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "request")
    def test_hold_stopped_blocked(self, req, info):
        self.assertEqual(o.test_hold(), "hold_blocked")
        req.assert_not_called()

    @patch.object(o, "unit_info", return_value=ACTIVE)
    @patch.object(o, "request")
    def test_hold_without_baseline_blocked(self, req, info):
        self.assertEqual(o.test_hold(), "hold_blocked")
        req.assert_not_called()

    @patch.object(o, "unit_info", return_value=ACTIVE)
    @patch.object(o, "request", return_value="routed")
    def test_hold_requires_connected(self, req, info):
        o.dns_guard.pending.return_value = True
        self.assertEqual(o.test_hold(), "hold_blocked")
        req.assert_called_once_with("state")

    @patch.object(o, "unit_info", return_value=ACTIVE)
    @patch.object(o, "request", side_effect=["connected", "routed", "routed"])
    @patch.object(o, "systemctl")
    def test_hold_leaves_backend_running(self, ctl, req, info):
        o.dns_guard.pending.return_value = True
        self.assertEqual(o.test_hold(), "hold_routed")
        self.assertEqual([call.args for call in req.call_args_list],
                         [("state",), ("disconnect",), ("state",)])
        ctl.assert_not_called()

    @patch.object(o, "unit_info", return_value=ACTIVE)
    @patch.object(o, "request", side_effect=["connected", TimeoutError])
    @patch.object(o, "cleanup")
    def test_hold_timeout_requires_explicit_recovery(self, cleanup, req, info):
        o.dns_guard.pending.return_value = True
        self.assertEqual(o.test_hold(), "recovery")
        cleanup.assert_not_called()

    @patch.object(o, "unit_info", return_value=ACTIVE)
    @patch.object(o, "request", side_effect=["connected", "routed", "connected"])
    def test_hold_lost_state_not_success(self, req, info):
        o.dns_guard.pending.return_value = True
        self.assertEqual(o.test_hold(), "recovery")

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value=CLEAR)
    @patch.object(o, "systemctl", return_value=subprocess.CompletedProcess([], 0))
    @patch.object(o, "request", side_effect=["clean", True, TimeoutError])
    @patch.object(o, "cleanup", return_value=True)
    def test_connect_request_timeout_reconciles_dns(self, cleanup, req, ctl, snap, info):
        o.dns_guard.verify_and_clear.return_value = "match"
        self.assertEqual(o.connect("free-us"), "failed_at_connect")
        cleanup.assert_called_once_with(force_stop=True, allow_recovery=False)

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", side_effect=[{"token": "present_unverified", "checks": dict(CLEAR["checks"], interface="conflict")}, CLEAR])
    def test_explicit_recovery_rechecks_kernel(self, snap, info):
        o.recovery.recover.return_value = True
        self.assertTrue(o.cleanup(allow_recovery=True))
        o.recovery.recover.assert_called_once()

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value={"token": "present_unverified", "checks": dict(CLEAR["checks"], interface="conflict")})
    def test_no_automatic_mutation_on_failure(self, snap, info):
        self.assertFalse(o.cleanup())
        o.recovery.recover.assert_not_called()

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value=CLEAR)
    @patch.object(o, "systemctl", return_value=subprocess.CompletedProcess([], 0))
    @patch.object(o, "request", side_effect=["clean", True, "connected", "connected"])
    @patch.object(o, "cleanup", return_value=True)
    def test_confirmation_failure_is_distinct(self, cleanup, req, ctl, snap, info):
        o.recovery.confirm.side_effect = o.recovery.ConfirmationError("inventory")
        o.dns_guard.verify_and_clear.return_value = "match"
        self.assertEqual(o.connect("free-us"), "failed_at_inventory")
        cleanup.assert_called_once_with(force_stop=True, allow_recovery=False)

    def test_stage_results_are_allowlisted(self):
        for code in p.CLEAN_STAGE_RESULTS:
            raw = json.dumps({"version": 1, "result": code}).encode()
            self.assertEqual(decode_result(0, raw), code)
        self.assertEqual(decode_result(0, b'{"version":1,"result":"failed_at_secret"}'), "unavailable")
