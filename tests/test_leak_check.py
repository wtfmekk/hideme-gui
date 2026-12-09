import contextlib
import io
import ipaddress
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hideme_gui import leak_check as l


class LeakCheckTests(unittest.TestCase):
    @patch.object(l.monitor, "ip")
    def test_route_categories(self, ip):
        for route, expected in (
            ({"table": 55555, "dev": "vpn"}, "vpn"),
            ({"table": "55555", "dev": "lo"}, "loopback_hold"),
            ({"dev": "enp4s0"}, "other"),
            ({"dev": "lo", "table": "local"}, "other"),
            ({}, "unknown"),
        ):
            ip.return_value = [route]
            self.assertEqual(l.route_kind("-4", "1.1.1.1"), expected)

    @patch.object(l, "route_kind", side_effect=["vpn", "other"])
    def test_mixed_samples_not_hidden(self, route):
        self.assertEqual(l.combined_routes("-4"), "vpn/other")

    @patch.object(l, "route_kind", side_effect=OSError("private"))
    def test_failed_lookup_unknown_not_blocked(self, route):
        self.assertEqual(l.combined_routes("-6"), "unknown/unknown")

    @patch.object(l.monitor, "ip")
    def test_guard_present(self, ip):
        ip.side_effect = [[{"table": 55555, "priority": 10}],
                          [{"table": "55555", "dst": "default", "dev": "lo"}]]
        self.assertEqual(l.guard("-4"), "present")

    @patch.object(l.monitor, "ip")
    def test_guard_partial(self, ip):
        ip.side_effect = [[{"table": 55555, "priority": 10}], []]
        self.assertEqual(l.guard("-6"), "partial")

    @patch.object(l.monitor, "ip")
    def test_guard_absent(self, ip):
        ip.side_effect = [[{"table": "main", "priority": 32766}], []]
        self.assertEqual(l.guard("-4"), "absent")

    @patch.object(l.monitor, "ip")
    def test_invalid_rule_table_unknown(self, ip):
        ip.side_effect = [[{"table": "unexpected"}], []]
        self.assertEqual(l.safe(lambda: l.guard("-4")), "unknown")

    def test_nameserver_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "resolv.conf"
            path.write_text("options timeout:1\nnameserver 192.0.2.1 # comment\nnameserver ::1\n")
            self.assertEqual(l.read_nameservers(path),
                             [ipaddress.ip_address("192.0.2.1"), ipaddress.ip_address("::1")])

    def test_invalid_nameserver_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "resolv.conf"
            path.write_text("nameserver example.invalid\n")
            with self.assertRaises(ValueError):
                l.read_nameservers(path)

    @patch.object(l, "read_nameservers", return_value=[ipaddress.ip_address("127.0.0.53")])
    @patch.object(l, "route_kind")
    def test_stub_not_claimed_safe(self, route, nameservers):
        self.assertEqual(l.dns_routes(), "local_stub_unverified")
        route.assert_not_called()

    @patch.object(l, "read_nameservers", return_value=[ipaddress.ip_address("192.0.2.1"), ipaddress.ip_address("2001:db8::1")])
    @patch.object(l, "route_kind", side_effect=["vpn", "other"])
    def test_mixed_dns_routes(self, route, nameservers):
        self.assertEqual(l.dns_routes(), "other/vpn")

    @patch.object(l.monitor, "unit", side_effect=[("active", "running", 1), ("inactive", "dead", 0)])
    @patch.object(l, "combined_routes", return_value="vpn/vpn")
    @patch.object(l, "guard", return_value="present")
    @patch.object(l, "dns_routes", return_value="vpn")
    def test_service_change_invalidates_snapshot(self, dns, guard, routes, unit):
        self.assertEqual(set(l.snapshot().values()), {"unknown"})

    @patch.object(l.monitor, "unit", return_value=("active", "running", 1))
    @patch.object(l, "combined_routes", return_value="vpn/vpn")
    @patch.object(l, "guard", return_value="present")
    @patch.object(l, "dns_routes", return_value="vpn")
    @patch.object(l.os, "geteuid", return_value=1000)
    @patch.object(l.sys, "argv", ["hideme-gui-leak-check"])
    def test_output_is_coarse(self, uid, dns, guard, routes, unit):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(l.main(), 0)
        self.assertIn("Managed backend: running", output.getvalue())
        self.assertIn("not a leak-test pass", output.getvalue())
        self.assertNotIn("1.1.1.1", output.getvalue())
