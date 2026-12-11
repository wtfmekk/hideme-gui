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
