import unittest

from hideme_gui.presentation import live_hero, live_subtitle, live_controls


class PresentationTests(unittest.TestCase):
    def test_routed_is_connected_not_protection_claim(self):
        self.assertEqual(live_hero("routes", False, False, None), ("VPN connected", "connected"))

    def test_idle(self):
        self.assertEqual(live_hero("idle", False, False, None), ("Disconnected", "idle"))

    def test_recovery_overrides_routes_and_operation(self):
        for state in ("routes", "idle", "unknown"):
            self.assertEqual(live_hero(state, True, True, "connect"),
                             ("Recovery required", "warning"))

    def test_authorization_pending_keeps_observed_state(self):
        self.assertEqual(live_hero("routes", False, False, "switch"), ("VPN connected", "connected"))

    def test_mutating_operation_overrides_stale_route_state(self):
        for operation, title in (("connect", "Connecting"), ("switch", "Switching server"),
                                 ("disconnect", "Disconnecting")):
            self.assertEqual(live_hero("routes", False, True, operation), (title, "pending"))

    def test_unknown_degraded_recovery_not_connected(self):
        for state in ("unknown", "degraded", "recovery", "unexpected"):
            self.assertEqual(live_hero(state, False, False, None)[1], "warning")

    def test_transition_is_pending(self):
        self.assertEqual(live_hero("transition", False, False, None)[1], "pending")


class LiveControlsTests(unittest.TestCase):
    def controls(self, state="idle", recovery=False, busy=False, paused=False,
                 operation=None, kind=None, available=False, requested=False):
        return live_controls(state, recovery, busy, paused, operation, kind, available, requested)

    def test_idle_has_only_connect_with_recovery_in_details(self):
        c = self.controls(kind="connect")
        self.assertTrue(c.connect_visible and c.connect_enabled and c.details_enabled)
        self.assertFalse(c.disconnect_visible or c.cancel_visible)

    def test_filter_no_selection_disables_connect(self):
        c = self.controls()
        self.assertTrue(c.connect_visible)
        self.assertFalse(c.connect_enabled)

    def test_connected_has_primary_disconnect(self):
        c = self.controls(state="routes")
        self.assertTrue(c.disconnect_visible and c.disconnect_enabled and c.disconnect_primary)
        self.assertFalse(c.connect_visible or c.cancel_visible)

    def test_experimental_switch_remains_distinct(self):
        c = self.controls(state="routes", kind="switch")
        self.assertTrue(c.connect_enabled and c.disconnect_enabled)
        self.assertEqual(c.connect_text, "Switch (experimental)")

    def test_pending_authorization_has_no_mutating_action(self):
        c = self.controls(state="routes", busy=True, operation="switch")
        self.assertTrue(c.cancel_visible)
        self.assertFalse(c.cancel_enabled or c.connect_visible or c.disconnect_visible)
        self.assertFalse(c.servers_enabled or c.details_enabled)

    def test_cooperative_cancel_enabled_only_at_boundary(self):
        c = self.controls(busy=True, paused=True, operation="connect", available=True)
        self.assertTrue(c.cancel_visible and c.cancel_enabled)
        self.assertFalse(c.connect_visible or c.disconnect_visible)

    def test_cancel_requested_is_disabled_and_visible(self):
        c = self.controls(busy=True, paused=True, operation="connect", requested=True)
        self.assertTrue(c.cancel_visible)
        self.assertFalse(c.cancel_enabled)
        self.assertEqual(c.cancel_text, "Cancellation requested…")

    def test_disconnect_in_progress_cannot_connect(self):
        c = self.controls(state="idle", busy=True, operation="disconnect")
        self.assertTrue(c.disconnect_visible)
        self.assertFalse(c.disconnect_enabled or c.connect_visible or c.cancel_visible)

    def test_recovery_and_unknown_never_enable_connect(self):
        for state, recovery in (("routes", True), ("idle", True), ("unknown", False), ("degraded", False)):
            c = self.controls(state=state, recovery=recovery)
            self.assertTrue(c.disconnect_visible and c.disconnect_enabled)
            self.assertFalse(c.connect_enabled or c.connect_visible)

    def test_subtitle_recovery_overrides_routes(self):
        self.assertIn("recovery", live_subtitle("routes", True, False, None))
        self.assertIn("paused", live_subtitle("routes", False, True, "switch"))
        self.assertIn("samples", live_subtitle("routes", False, False, None))


class DiagnosticsTests(unittest.TestCase):
    def summary(self, **fields):
        from hideme_gui.presentation import diagnostics
        return diagnostics(live=True, **fields)

    def test_idle_summary(self):
        report = self.summary(state="idle")
        self.assertIn("known VPN routes absent", report)
        self.assertIn("Operation: None\nLast result: None", report)
        self.assertIn("protection unverified", report)

    def test_no_raw_values(self):
        raw = "192.0.2.1\nsecret=token /home/example"
        report = self.summary(state=raw, operation=raw, stage=raw, result=raw, requested=raw)
        self.assertNotIn("192.0.2.1", report)
        self.assertNotIn("secret", self.summary(state="routes", requested=raw))
        self.assertNotIn("secret", report)

    def test_request_requires_healthy_routes(self):
        for fields in (dict(state="idle"), dict(state="routes", paused=True),
                       dict(state="routes", recovery=True)):
            self.assertNotIn("France", self.summary(requested="France", **fields))
        self.assertIn("France (exit unverified)", self.summary(state="routes", requested="France"))

    def test_pending_and_previous_result_distinct(self):
        report = self.summary(operation="status", state="routes", result="denied")
        self.assertIn("Awaiting authorization", report)
        self.assertIn("Last result: Administrator authorization denied", report)
        self.assertIn("IPv4 and IPv6", report)

    def test_cancellation_pending_and_uncertain(self):
        fields = dict(operation="connect", stage="connect", cancelling=True, paused=True)
        self.assertIn("Cancellation requested, awaiting result", self.summary(**fields))
        self.assertIn("delivery uncertain", self.summary(uncertain=True, **fields))
        self.assertIn("Observation: Paused", self.summary(**fields))

    def test_recovery_survives_previous_success(self):
        report = self.summary(state="idle", recovery=True, result="connected", stage="connect")
        self.assertIn("Recovery required: Yes", report)
        self.assertNotIn("Progress:", report)

    def test_simulation_excludes_live_fields(self):
        from hideme_gui.presentation import diagnostics
        from hideme_gui.workflow import Stage
        report = diagnostics(live=False, state=Stage.CONNECTED, result="connected")
        self.assertIn("Simulated state: Connected", report)
        self.assertIn("No real VPN protection", report)
        self.assertNotIn("Backend reports", report)


class TrayStatusTests(unittest.TestCase):
    def test_live_tracks_observation_and_recovery(self):
        from hideme_gui.presentation import tray_status
        for state, recovery, paused, expected in (
            ("idle", False, False, "idle"), ("routes", False, False, "connected"),
            ("routes", True, False, "warning"), ("routes", False, True, "pending"),
            ("unknown", False, False, "warning"),
        ):
            text, tone = tray_status(True, *live_hero(state, recovery, paused, "connect"))
            self.assertEqual(tone, expected)
            self.assertIn("Protection unverified", text)

    def test_simulation_never_uses_live_green(self):
        from hideme_gui.presentation import tray_status
        text, tone = tray_status(False, "Connected", "connected")
        self.assertEqual(tone, "simulation")
        self.assertIn("Simulation", text)
        self.assertIn("No VPN protection", text)

    def test_unrecognized_tone_falls_back_to_warning(self):
        from hideme_gui.presentation import tray_status
        text, tone = tray_status(True, "VPN connected", "unexpected")
        self.assertEqual(tone, "warning")
        self.assertNotIn("connected", text)


class LiveNoticeTests(unittest.TestCase):
    def setUp(self):
        from hideme_gui.presentation import LiveNotices
        self.events = LiveNotices()

    def test_success_requires_fresh_routes_once(self):
        self.assertIsNone(self.events.observe("routes", False))
        self.assertIsNone(self.events.result("connect", "connected", False))
        self.assertIsNone(self.events.observe("unknown", False))
        self.assertEqual(self.events.observe("routes", False), "connected")
        self.assertIsNone(self.events.observe("routes", False))

    def test_status_and_cancellation_silent(self):
        self.assertIsNone(self.events.result("status", "connected", False))
        self.assertIsNone(self.events.observe("routes", False))
        self.assertIsNone(self.events.result("status", "stopped", False))
        self.assertIsNone(self.events.result("connect", "cancelled_dns_verified", False))

    def test_recovery_overrides_success_and_resets_after_cleanup(self):
        self.events.result("connect", "connected", False)
        self.assertEqual(self.events.observe("unknown", True), "recovery")
        self.assertIsNone(self.events.observe("routes", True))
        self.assertEqual(self.events.result("disconnect", "stopped", False), "disconnected")
        self.assertIsNone(self.events.observe("routes", False))
        self.assertEqual(self.events.observe("recovery", True), "recovery")

    def test_failure_and_denial_use_fixed_categories(self):
        self.assertEqual(self.events.result("connect", "failed_clean", False), "failed")
        self.assertEqual(self.events.result("connect", "denied", False), "denied")
        self.assertEqual(self.events.result("connect", "unavailable", True), "recovery")


class GuardPresentationTests(unittest.TestCase):
    def test_guarded_state_no_ordinary_success(self):
        from hideme_gui.presentation import LiveNotices, diagnostics
        events = LiveNotices()
        events.result("switch", "connected", False)
        self.assertIsNone(events.observe("guarded", False))
        self.assertIsNone(events.observe("routes", False))
        self.assertEqual(live_hero("guarded", False, False, None)[1], "warning")
        report = diagnostics(live=True, state="guarded", requested="Germany")
        self.assertIn("Guard health unverified", report)
        self.assertNotIn("Germany", report)

    def test_idle_details_explain_private_state_limit(self):
        from hideme_gui.presentation import diagnostics
        self.assertIn("Private recovery records", diagnostics(live=True, state="idle"))


class AuthorizationNoticeTests(unittest.TestCase):
    def test_launch_outcomes_use_distinct_notices(self):
        from hideme_gui.presentation import LiveNotices, diagnostics
        events = LiveNotices()
        for code, message in (("dismissed", "Administrator authorization dismissed."),
                              ("authorization_failed", "Administrator authorization or helper launch failed.")):
            self.assertEqual(events.result("status", code, False), code)
            self.assertIn(message, diagnostics(live=True, result=code))

    def test_authorization_messages_do_not_clear_recovery(self):
        from hideme_gui.presentation import LiveNotices
        events = LiveNotices()
        self.assertEqual(events.result("disconnect", "dismissed", True), "recovery")
        self.assertIsNone(events.result("disconnect", "authorization_failed", True))
