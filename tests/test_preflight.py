import json
import subprocess
import unittest
from unittest.mock import patch

from hideme_gui import preflight as p
from hideme_gui import preflight_client as c


def result(code=0, data=b""):
    return subprocess.CompletedProcess([], code, data, b"")


class PreflightTests(unittest.TestCase):
    @patch.object(p, "run")
    def test_processes(self, run):
        for code, data, expected in [(1, b"", "clear"), (0, b"123", "conflict"), (2, b"", "unknown")]:
            run.return_value = result(code, data)
            self.assertEqual(p.processes(), expected)

    @patch.object(p, "run")
    def test_unit_restart(self, run):
        run.return_value = result(data=b"hide.me@free-us.service loaded activating auto-restart description")
        self.assertEqual(p.units(), "conflict")
        run.return_value = result(data=b"hide.me@free-us.service loaded inactive dead description")
        self.assertEqual(p.units(), "clear")
        run.return_value = result(data=b"unexpected output")
        self.assertEqual(p.units(), "unknown")

    @patch.object(p, "run")
    def test_no_units(self, run):
        run.return_value = result()
        self.assertEqual(p.units(), "clear")

    @patch.object(p, "ip_objects")
    def test_table_conflict(self, ip):
        for table in (55555, "55555"):
            ip.return_value = [{"table": table}]
            self.assertEqual(p.table_state("-4", True), "conflict")
            self.assertEqual(p.table_state("-6", False), "conflict")
        ip.return_value = [{"table": "main"}, {"table": 255}, {"dst": "default"}]
        self.assertEqual(p.table_state("-4", False), "clear")
        ip.return_value = [{"table": "unrecognized_name"}]
        self.assertEqual(p.table_state("-6", True), "unknown")

    @patch.object(p, "run")
    def test_ip_invalid(self, run):
        for data in (b"garbage", b"{}", b"[1]"):
            run.return_value = result(data=data)
            self.assertEqual(p.safe(lambda: p.ip_objects("-4", "rule", "show")), "unknown")
        run.return_value = result(1)
        self.assertEqual(p.safe(lambda: p.ip_objects("-6", "rule", "show")), "unknown")

    @patch.object(p, "ip_objects")
    def test_interface(self, ip):
        ip.return_value = [{"ifname": "lo"}, {"ifname": "vpn"}]
        self.assertEqual(p.interface(), "conflict")
        ip.return_value = [{"ifname": "lo"}]
        self.assertEqual(p.interface(), "clear")
        ip.return_value = []
        self.assertEqual(p.interface(), "unknown")

    @patch.object(p, "readiness", return_value="present_unverified")
    @patch.object(p, "run", side_effect=OSError("sensitive example"))
    def test_snapshot_fails_closed(self, run, token):
        obj = p.snapshot()
        self.assertEqual(set(obj["checks"]), set(p.KEYS))
        self.assertTrue(all(x == "unknown" for x in obj["checks"].values()))
        self.assertNotIn("sensitive", json.dumps(obj))
        self.assertFalse(c.ready(obj))

    @patch.object(p, "snapshot")
    @patch.object(p.os, "geteuid", return_value=1000)
    def test_nonroot_denied(self, uid, snapshot):
        self.assertEqual(p.main(), 2)
        snapshot.assert_not_called()


class ClientTests(unittest.TestCase):
    def sample(self):
        return {"version": 1, "token": "present_unverified",
                "checks": dict.fromkeys(c.LABELS, "clear")}

    def test_clear_is_not_protection(self):
        obj = c.parse_reply(json.dumps(self.sample()).encode())
        self.assertTrue(c.ready(obj))
        self.assertIn("Snapshot clear. This check did not start a VPN connection.", c.summary(obj))
        self.assertIn("not proof of VPN protection", c.summary(obj))
        self.assertNotIn("still disabled", c.summary(obj))

    def test_missing_token_never_reports_clear_snapshot(self):
        obj = self.sample()
        obj["token"] = "missing"
        self.assertNotIn("Snapshot clear", c.summary(obj))
        self.assertIn("blocked", c.summary(obj))

    def test_unknown_blocks(self):
        obj = self.sample()
        obj["checks"]["ipv6_routes"] = "unknown"
        self.assertFalse(c.ready(obj))
        self.assertIn("blocked", c.summary(obj))

    def test_invalid_reply(self):
        for value in ("raw secret", {}, None):
            obj = self.sample()
            obj["checks"]["units"] = value
            with self.assertRaises(ValueError):
                c.parse_reply(json.dumps(obj).encode())
        obj = self.sample()
        obj["extra"] = "private"
        with self.assertRaises(ValueError):
            c.parse_reply(json.dumps(obj).encode())

    def test_token_missing_blocks(self):
        obj = self.sample()
        obj["token"] = "missing"
        self.assertFalse(c.ready(obj))


class InventoryTests(unittest.TestCase):
    @patch.object(p, "ip_objects", return_value=[])
    def test_empty_rules_unknown_both_families(self, ip):
        for family in ("-4", "-6"):
            self.assertEqual(p.table_state(family, True), "unknown")

    @patch.object(p, "ip_objects", return_value=[])
    def test_empty_routes_still_clear(self, ip):
        for family in ("-4", "-6"):
            self.assertEqual(p.table_state(family, False), "clear")
