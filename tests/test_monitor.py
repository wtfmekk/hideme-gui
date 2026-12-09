import json
import unittest
from unittest.mock import patch

from hideme_gui import monitor as m


class MonitorTests(unittest.TestCase):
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
    def test_routes_and_counters(self, counter, route, unit):
        self.assertEqual(m.sample(), {"version": 1, "state": "routes", "rx": 100, "tx": 200})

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
        for obj in ({"version": 1, "state": "routes", "rx": 1, "tx": 2, "ip": "private"},
                    {"version": 1, "state": "idle", "rx": 1, "tx": None},
                    {"version": 1, "state": "routes", "rx": True, "tx": None}):
            with self.assertRaises(ValueError):
                m.parse_reply(json.dumps(obj).encode())

    def test_parse_valid(self):
        self.assertEqual(m.parse_reply(b'{"version":1,"state":"routes","rx":1,"tx":null}')["rx"], 1)

    @patch.object(m, "unit", side_effect=[("active", "running", 12), ("inactive", "dead", 0)])
    @patch.object(m, "route_is_vpn", return_value=True)
    @patch.object(m, "counter", return_value=100)
    def test_service_changed_mid_sample(self, counter, route, unit):
        self.assertEqual(m.sample(), {"version": 1, "state": "unknown", "rx": None, "tx": None})
