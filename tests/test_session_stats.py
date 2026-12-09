import unittest

from hideme_gui.session_stats import (
    Reading, RequestedServer, SessionStats, format_bytes, format_duration,
    format_rate, format_reading,
)


def sample(rx=1000, tx=2000, identity=(12, 15), state="routes"):
    return {"state": state, "rx": rx, "tx": tx, "identity": identity}


class StatsTests(unittest.TestCase):
    def setUp(self):
        self.stats = SessionStats()

    def test_first_sample_has_no_rate(self):
        self.assertEqual(self.stats.observe(sample(), 10), Reading(0, 0, 0))

    def test_measured_time_and_session_delta(self):
        self.stats.observe(sample(), 10)
        self.assertEqual(self.stats.observe(sample(251000, 127000), 12),
                         Reading(2, 250000, 125000, 1000000, 500000))
        self.assertEqual(self.stats.observe(sample(251000, 127000), 15),
                         Reading(5, 250000, 125000, 0, 0))

    def test_fractional_poll_interval(self):
        self.stats.observe(sample(), 10)
        self.assertEqual(self.stats.observe(sample(1100, 2100), 12.5).down_bps, 320)

    def test_interface_replacement_resets(self):
        self.stats.observe(sample(), 10)
        self.assertEqual(self.stats.observe(sample(9000, 9000, (12, 16)), 12), Reading(0, 0, 0))

    def test_backend_replacement_resets(self):
        self.stats.observe(sample(), 10)
        self.assertEqual(self.stats.observe(sample(9000, 9000, (13, 15)), 12), Reading(0, 0, 0))

    def test_counter_reset(self):
        self.stats.observe(sample(), 10)
        self.assertEqual(self.stats.observe(sample(900, 3000), 12), Reading(0, 0, 0))

    def test_gap_and_nonmonotonic_clock_reset(self):
        for now in (19, 10, 9):
            self.stats.reset()
            self.stats.observe(sample(), 10)
            self.assertEqual(self.stats.observe(sample(9000, 9000), now), Reading(0, 0, 0))

    def test_bad_clock_unavailable(self):
        self.assertEqual(self.stats.observe(sample(), float("nan")), Reading())

    def test_nonrouted_clears(self):
        for state in ("idle", "unknown", "degraded", "recovery", "transition"):
            self.stats.observe(sample(), 10)
            self.assertEqual(self.stats.observe(sample(state=state), 12), Reading())
            self.assertEqual(self.stats.observe(sample(9000, 9000), 14), Reading(0, 0, 0))

    def test_missing_counter_or_identity_clears(self):
        for kwargs in ({"rx": None}, {"tx": None}, {"identity": None}):
            self.stats.observe(sample(), 10)
            self.assertEqual(self.stats.observe(sample(**kwargs), 12), Reading())
            self.assertEqual(self.stats.observe(sample(9000, 9000), 14), Reading(0, 0, 0))

    def test_explicit_pause_reset(self):
        self.stats.observe(sample(), 10)
        self.stats.reset()
        self.assertEqual(self.stats.observe(sample(9000, 9000), 12), Reading(0, 0, 0))

    def test_formatters(self):
        self.assertEqual(format_rate(None), "—")
        self.assertEqual(format_rate(0), "0 bit/s")
        self.assertEqual(format_rate(1250000), "1.25 Mbit/s")
        self.assertEqual(format_rate(1250), "1.25 kbit/s")
        self.assertEqual(format_rate(2e9), "2.00 Gbit/s")
        self.assertEqual(format_bytes(1024**2), "1.00 MiB")
        self.assertEqual(format_bytes(0), "0 B")
        self.assertEqual(format_duration(3661), "01:01:01")
        self.assertIn("Download: —", format_reading(Reading()))

    def test_existing_session_location_unknown(self):
        self.assertIsNone(RequestedServer().observe(sample()))

    def test_request_bound_to_observed_identity(self):
        server = RequestedServer()
        server.connected("United States")
        self.assertEqual(server.observe(sample()), "United States")
        self.assertEqual(server.observe(sample(9000, 9000)), "United States")
        self.assertIsNone(server.observe(sample(identity=(12, 16))))

    def test_request_cleared_on_nonrouted(self):
        server = RequestedServer()
        server.connected("United States")
        self.assertIsNone(server.observe(sample(state="recovery")))
        self.assertIsNone(server.observe(sample()))

    def test_request_cleared_without_identity(self):
        server = RequestedServer()
        server.connected("United States")
        self.assertIsNone(server.observe(sample(identity=None)))
        self.assertIsNone(server.observe(sample()))
