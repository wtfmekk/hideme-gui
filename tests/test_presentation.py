import unittest

from hideme_gui.presentation import live_hero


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
