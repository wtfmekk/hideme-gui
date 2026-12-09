"""Synthetic nft JSON and mocked operations only: no actual networking."""
import copy
import json
import unittest
from unittest.mock import patch, call

from hideme_gui import switch_guard as g, recovery as r
from hideme_gui.live_protocol import SWITCH_MARK

TAG = "hideme-gui:" + "1" * 32


def fixture():
    items = [{"metainfo": {"json_schema_version": 1}},
             {"table": {"family": "inet", "name": g.TABLE, "handle": 7, "comment": TAG}}]
    for i, chain in enumerate(g.CHAINS):
        items.append({"chain": {"family": "inet", "table": g.TABLE, "name": chain,
                                 "handle": i + 8, "type": "filter", "hook": chain,
                                 "prio": g.PRIORITY, "policy": "drop"}})
        for j, (key, value) in enumerate((("oifname", "lo"), ("oifname", "vpn"), ("mark", SWITCH_MARK))):
            items.append({"rule": {"family": "inet", "table": g.TABLE, "chain": chain,
                                   "handle": 10 + i * 3 + j,
                                   "expr": [{"match": {"op": "==", "left": {"meta": {"key": key}},
                                                       "right": value}}, {"accept": None}]}})
    return {"nftables": items}


def encoded(obj):
    return json.dumps(obj).encode("ascii")


class GuardTests(unittest.TestCase):
    def test_complete_guard(self):
        self.assertEqual(g.check_table(encoded(fixture()), TAG), 7)

    def test_reject_wrong_tag(self):
        with self.assertRaises(ValueError):
            g.check_table(encoded(fixture()), "hideme-gui:" + "2" * 32)

    def test_reject_extra_rule(self):
        obj = fixture()
        obj["nftables"].append(copy.deepcopy(obj["nftables"][-1]))
        with self.assertRaises(ValueError):
            g.check_table(encoded(obj), TAG)

    def test_reject_accept_policy(self):
        obj = fixture()
        obj["nftables"][2]["chain"]["policy"] = "accept"
        with self.assertRaises(ValueError):
            g.check_table(encoded(obj), TAG)

    def test_reject_missing_rule(self):
        obj = fixture()
        obj["nftables"].pop()
        with self.assertRaises(ValueError):
            g.check_table(encoded(obj), TAG)

    def test_reject_missing_hook(self):
        obj = fixture()
        obj["nftables"] = obj["nftables"][:6]
        with self.assertRaises(ValueError):
            g.check_table(encoded(obj), TAG)

    def test_reject_wrong_mark(self):
        obj = fixture()
        obj["nftables"][-1]["rule"]["expr"][0]["match"]["right"] = 1
        with self.assertRaises(ValueError):
            g.check_table(encoded(obj), TAG)

    def test_reject_dormant_table(self):
        obj = fixture()
        obj["nftables"][1]["table"]["flags"] = ["dormant"]
        with self.assertRaises(ValueError):
            g.check_table(encoded(obj), TAG)

    def test_batch_has_both_drop_hooks_and_no_flush(self):
        batch = g.batch(TAG).decode("ascii")
        self.assertIn("create table inet " + g.TABLE, batch)
        self.assertEqual(batch.count("policy drop"), 2)
        self.assertEqual(batch.count("meta mark " + hex(SWITCH_MARK)), 2)
        self.assertNotIn("flush", batch)
        with self.assertRaises(ValueError):
            g.batch("invalid")

    @patch.object(g, "pending", return_value=False)
    @patch.object(g, "tables", return_value=[("inet", "foreign")])
    @patch.object(g, "create_tag")
    @patch.object(g, "nft")
    def test_existing_firewall_blocks_install(self, nft, tag, tables, pending):
        self.assertFalse(g.ensure())
        tag.assert_not_called()
        nft.assert_not_called()

    @patch.object(g, "pending", return_value=False)
    @patch.object(g, "tables", return_value=[])
    @patch.object(g, "create_tag", return_value=TAG)
    @patch.object(g, "nft", side_effect=OSError)
    @patch.object(g, "release")
    def test_apply_failure_does_not_release(self, release, nft, tag, tables, pending):
        self.assertFalse(g.ensure())
        nft.assert_called_once_with("-f", "-", data=g.batch(TAG))
        release.assert_not_called()

    @patch.object(g, "pending", return_value=True)
    @patch.object(g, "verified", return_value=True)
    @patch.object(g, "nft")
    def test_existing_owned_guard_reused(self, nft, verified, pending):
        self.assertTrue(g.ensure())
        nft.assert_not_called()

    @patch.object(g, "pending", return_value=True)
    @patch.object(g, "read_tag", return_value=TAG)
    @patch.object(g, "tables", return_value=[("inet", g.TABLE)])
    @patch.object(g, "table_handle", side_effect=ValueError)
    @patch.object(g, "nft")
    def test_foreign_or_modified_table_not_deleted(self, nft, handle, tables, tag, pending):
        self.assertFalse(g.release())
        nft.assert_not_called()

    @patch.object(g, "pending", return_value=True)
    @patch.object(g, "read_tag", return_value=TAG)
    @patch.object(g, "tables", side_effect=[[("inet", g.TABLE), ("inet", "foreign")], [("inet", "foreign")]])
    @patch.object(g, "table_handle", return_value=7)
    @patch.object(g, "nft")
    @patch.object(g, "MARKER")
    def test_owned_release_by_handle_only(self, marker, nft, handle, tables, tag, pending):
        self.assertTrue(g.release())
        nft.assert_called_once_with("delete", "table", "inet", "handle", "7")
        marker.unlink.assert_called_once_with()

    def test_marked_recovery_selector(self):
        item = {"priority": 10, "src": "all", "table": "55555",
                "not": None, "fwmark": hex(SWITCH_MARK)}
        self.assertTrue(r.marked_rule(item))
        self.assertIn(hex(SWITCH_MARK) + "/0xffffffff", r.rule_args("-4", item))
        for change in ({"fwmark": 1}, {"fwmask": "0xff"}, {"not": False}):
            with self.assertRaises(ValueError):
                r.rule_args("-4", dict(item, **change))
