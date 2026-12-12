import unittest

from hideme_gui.live_ui import ObservationGate
from hideme_gui.session_stats import SessionStats, RequestedServer


class ObservationGateTests(unittest.TestCase):
    def setUp(self):
        self.gate = ObservationGate()

    def test_authorization_pending_is_not_paused(self):
        self.assertFalse(self.gate.started)
        self.assertFalse(self.gate.paused)

    def test_denial_preserves_observation_for_every_operation(self):
        for operation in ("connect", "disconnect", "switch", "status"):
            self.assertTrue(self.gate.preserve_result(operation, "denied"))

    def test_read_only_stages_keep_observing(self):
        for stage in ("switch_check", "preflight", "status"):
            self.assertFalse(self.gate.observe_stage(stage))
            self.assertFalse(self.gate.paused)
        self.assertTrue(self.gate.started)

    def test_switch_teardown_pauses_once(self):
        self.assertFalse(self.gate.observe_stage("switch_check"))
        self.assertTrue(self.gate.observe_stage("switch_shutdown"))
        self.assertFalse(self.gate.observe_stage("verify_routes"))
        self.assertFalse(self.gate.observe_stage("preflight"))
        self.assertTrue(self.gate.paused)

    def test_all_mutating_stages_pause_even_if_earlier_frames_missing(self):
        for stage in ("prepare", "start", "initial_state", "configure", "connect",
                      "connected_state", "journal", "switch_gap", "shutdown",
                      "rollback", "cancel_cleanup", "verify_routes", "verify_dns",
                      "recover", "hold"):
            self.gate.reset()
            self.assertTrue(self.gate.observe_stage(stage), stage)
            self.assertTrue(self.gate.paused)

    def test_denial_after_root_stage_not_preserved(self):
        self.gate.observe_stage("switch_check")
        self.assertFalse(self.gate.preserve_result("switch", "denied"))

    def test_explicit_unchanged_switch_results_preserved(self):
        self.gate.observe_stage("switch_check")
        for code in ("switch_cancelled_unchanged", "switch_token_missing"):
            self.assertTrue(self.gate.preserve_result("switch", code))
            self.assertFalse(self.gate.preserve_result("connect", code))

    def test_changed_or_uncertain_results_never_preserved(self):
        for code in ("connected", "unavailable", "busy", "recovery", "dns_recovery",
                     "switch_new_blocked", "switch_cancelled_disconnected",
                     "cancelled_dns_verified", "stopped_dns_verified"):
            self.assertFalse(self.gate.preserve_result("switch", code), code)

    def test_no_preservation_after_pause(self):
        self.gate.observe_stage("switch_shutdown")
        for code in ("denied", "switch_cancelled_unchanged", "switch_token_missing"):
            self.assertFalse(self.gate.preserve_result("switch", code))

    def test_reset_for_next_operation(self):
        self.gate.observe_stage("switch_shutdown")
        self.gate.reset()
        self.assertFalse(self.gate.paused)
        self.assertFalse(self.gate.started)
        self.assertTrue(self.gate.preserve_result("switch", "denied"))

    def test_continuous_samples_can_preserve_statistics_and_server(self):
        stats = SessionStats()
        server = RequestedServer()
        server.connected("United States")
        sample = {"state": "routes", "identity": [12, 15], "rx": 1000, "tx": 2000}
        stats.observe(sample, 10)
        server.observe(sample)
        sample["rx"] = 3000
        stats.observe(sample, 12)
        server.observe(sample)
        self.assertTrue(self.gate.preserve_result("switch", "denied"))
        sample["rx"] = 5000
        reading = stats.observe(sample, 14)
        self.assertEqual(reading.seconds, 4)
        self.assertEqual(reading.received, 4000)
        self.assertEqual(server.observe(sample), "United States")

    def test_changed_observations_are_not_restored_by_denial(self):
        stats = SessionStats()
        server = RequestedServer()
        server.connected("United States")
        sample = {"state": "routes", "identity": [12, 15], "rx": 1000, "tx": 2000}
        stats.observe(sample, 10)
        server.observe(sample)
        stats.observe({"state": "unknown"}, 12)
        server.observe({"state": "unknown"})
        self.assertTrue(self.gate.preserve_result("switch", "denied"))
        self.assertEqual(stats.observe(sample, 14).seconds, 0)
        self.assertIsNone(server.observe(sample))


    def test_connected_status_preserves_only_current_healthy_observation(self):
        self.gate.observe_stage("status")
        self.assertTrue(self.gate.preserve_result("status", "connected", "routes", False))
        self.assertFalse(self.gate.preserve_result("status", "connected", "unknown", False))
        self.assertFalse(self.gate.preserve_result("status", "connected", "routes", True))
        self.assertFalse(self.gate.preserve_result("status", "recovery", "routes", False))
        self.gate.observe_stage("shutdown")
        self.assertFalse(self.gate.preserve_result("status", "connected", "routes", False))


class RecoveryResultTests(unittest.TestCase):
    def test_all_read_only_replies_preserve_existing_latch(self):
        from hideme_gui.live_protocol import MESSAGES
        from hideme_gui.live_ui import result_state
        for code in MESSAGES:
            with self.subTest(code=code):
                self.assertTrue(result_state("status", code, True, False)[0])

    def test_only_explicit_success_can_clear_existing_latch(self):
        from hideme_gui.live_protocol import MESSAGES
        from hideme_gui.live_ui import result_state
        for operation in ("disconnect", "connect", "switch", None):
            for code in MESSAGES:
                clear = operation == "disconnect" and code in ("stopped", "stopped_dns_verified")
                with self.subTest(operation=operation, code=code):
                    self.assertEqual(result_state(operation, code, True, True)[0], not clear)

    def test_stopped_status_distinguishes_idle_from_lost_routes(self):
        from hideme_gui.live_ui import result_state
        self.assertEqual(result_state("status", "stopped", False, False), (False, False))
        self.assertEqual(result_state("status", "stopped", False, True), (True, True))
        self.assertEqual(result_state("disconnect", "stopped", True, True), (False, False))


class AuthorizationGateTests(unittest.TestCase):
    def test_only_prestart_authorization_outcomes_preserve_observation(self):
        for code in ("dismissed", "authorization_failed"):
            for stage in ("preflight", "shutdown"):
                gate = ObservationGate()
                self.assertTrue(gate.preserve_result("disconnect", code, "routes"))
                gate.observe_stage(stage)
                self.assertFalse(gate.preserve_result("disconnect", code, "routes"))
