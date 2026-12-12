import json
import unittest
from unittest.mock import patch

from hideme_gui import monitor as m


class MonitorTests(unittest.TestCase):
    def setUp(self):
        marker = patch.object(m, "switch_guard_pending", return_value=False)
        marker.start()
        self.addCleanup(marker.stop)

    @patch.object(m, "unit", return_value=("inactive", "dead", 0))
    @patch.object(m, "residue", return_value=False)
    def test_idle(self, residue, unit):
        self.assertEqual(m.sample()["state"], "idle")

    @patch.object(m, "unit", return_value=("inactive", "dead", 0))
    @patch.object(m, "residue", return_value=True)
    def test_orphan_routes(self, residue, unit):
        self.assertEqual(m.sample()["state"], "recovery")

    @patch.object(m, "unit", return_value=("failed", "failed", 0))
    def test_crashed(self, unit):
        self.assertEqual(m.sample()["state"], "recovery")

    @patch.object(m, "unit", return_value=("active", "running", 12))
    @patch.object(m, "route_is_vpn", return_value=True)
    @patch.object(m, "counter", side_effect=[100, 200])
    @patch.object(m, "interface_index", return_value=15)
    def test_routes_and_counters(self, index, counter, route, unit):
        self.assertEqual(m.sample(), {"version": 2, "state": "routes", "rx": 100, "tx": 200, "identity": [12, 15]})

    @patch.object(m, "unit", return_value=("active", "running", 12))
    @patch.object(m, "route_is_vpn", side_effect=[True, False])
    def test_ipv6_missing(self, route, unit):
        self.assertEqual(m.sample()["state"], "degraded")

    @patch.object(m, "unit", side_effect=OSError("private"))
    def test_unavailable(self, unit):
        self.assertEqual(m.sample()["state"], "unknown")

    @patch.object(m, "ip")
    def test_route_table_and_device(self, ip):
        ip.return_value = [{"dev": "vpn", "table": 55555}]
        self.assertTrue(m.route_is_vpn("-4", "1.1.1.1"))
        ip.return_value = [{"dev": "enp4s0", "table": 55555}]
        self.assertFalse(m.route_is_vpn("-4", "1.1.1.1"))
        ip.return_value = [{"dev": "vpn"}]
        self.assertFalse(m.route_is_vpn("-4", "1.1.1.1"))

    @patch.object(m, "ip", side_effect=[
        [{"table": 55555}], [], [{"table": "local"}], [], [{"ifname": "lo"}]])
    def test_residue(self, ip):
        self.assertTrue(m.residue())

    def test_parse_rejects_sensitive_fields(self):
        for obj in ({"version": 2, "state": "routes", "rx": 1, "tx": 2, "identity": [12, 15], "ip": "private"},
                    {"version": 2, "state": "idle", "rx": 1, "tx": None, "identity": None},
                    {"version": 2, "state": "routes", "rx": True, "tx": None, "identity": [12, 15]}):
            with self.assertRaises(ValueError):
                m.parse_reply(json.dumps(obj).encode())

    def test_parse_valid(self):
        self.assertEqual(m.parse_reply(b'{"version":2,"state":"routes","rx":1,"tx":null,"identity":[12,15]}')["rx"], 1)

    @patch.object(m, "unit", side_effect=[("active", "running", 12), ("inactive", "dead", 0)])
    @patch.object(m, "route_is_vpn", return_value=True)
    @patch.object(m, "counter", return_value=100)
    @patch.object(m, "interface_index", return_value=15)
    def test_service_changed_mid_sample(self, index, counter, route, unit):
        self.assertEqual(m.sample(), {"version": 2, "state": "unknown", "rx": None, "tx": None, "identity": None})

    @patch.object(m, "unit", return_value=("active", "running", 12))
    @patch.object(m, "route_is_vpn", return_value=True)
    @patch.object(m, "counter", return_value=100)
    @patch.object(m, "interface_index", side_effect=[15, 16])
    def test_interface_changed_mid_sample(self, index, counter, route, unit):
        self.assertEqual(m.sample(), {"version": 2, "state": "unknown", "rx": None, "tx": None, "identity": None})

    @patch.object(m, "unit", return_value=("active", "running", 12))
    @patch.object(m, "route_is_vpn", return_value=True)
    @patch.object(m, "counter", return_value=100)
    @patch.object(m, "interface_index", return_value=None)
    def test_missing_identity_withholds_counters(self, index, counter, route, unit):
        self.assertEqual(m.sample(), {"version": 2, "state": "routes", "rx": None, "tx": None, "identity": None})

    def test_invalid_identity_rejected(self):
        for identity in ([True, 15], [12, 0], [12], "12:15", None):
            with self.assertRaises(ValueError):
                m.parse_reply(json.dumps({"version": 2, "state": "routes", "rx": 1,
                                          "tx": 2, "identity": identity}).encode())

    def test_old_monitor_protocol_rejected(self):
        with self.assertRaises(ValueError):
            m.parse_reply(b'{"version":1,"state":"routes","rx":1,"tx":2}')


class GuardObservationTests(unittest.TestCase):
    @patch.object(m, "unit", return_value=("active", "running", 9))
    @patch.object(m, "route_is_vpn", return_value=True)
    @patch.object(m, "interface_index", return_value=7)
    @patch.object(m, "switch_guard_pending", return_value=True)
    @patch.object(m, "counter")
    def test_active_marker_is_qualified_without_identity(self, counter, marker, index, route, unit):
        sample = m.sample()
        self.assertEqual(sample, dict(version=2, state="guarded", identity=None, rx=None, tx=None))
        self.assertEqual(m.parse_reply(json.dumps(sample).encode()), sample)
        counter.assert_not_called()

    @patch.object(m, "unit", return_value=("active", "running", 9))
    @patch.object(m, "route_is_vpn", return_value=False)
    @patch.object(m, "switch_guard_pending", return_value=True)
    def test_marker_without_routes_requires_recovery(self, marker, route, unit):
        self.assertEqual(m.sample()["state"], "recovery")

    @patch.object(m, "unit", return_value=("active", "running", 9))
    @patch.object(m, "route_is_vpn", return_value=True)
    @patch.object(m, "switch_guard_pending", side_effect=PermissionError)
    def test_unreadable_marker_state_is_unknown(self, marker, route, unit):
        self.assertEqual(m.sample()["state"], "unknown")
