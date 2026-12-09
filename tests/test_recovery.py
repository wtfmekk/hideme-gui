import unittest
from unittest.mock import patch, call
from hideme_gui import recovery as r

RULE = {"priority": 10, "src": "all", "table": 55555}
LO = {"dst": "default", "dev": "lo", "table": 55555}
VPN = {"dst": "0.0.0.0/1", "dev": "vpn", "gateway": "10.0.0.1", "table": 55555}
THROW = {"dst": "192.0.2.0/24", "type": "throw", "table": 55555}
TAG = {"index": 123, "alias": "hideme-gui:" + "1" * 32}


def state(rules=(), routes=()):
    return {"-4": {"rules": list(rules), "routes": list(routes)},
            "-6": {"rules": [], "routes": []}}


class RecoveryTests(unittest.TestCase):
    def test_exact_rule_selector(self):
        self.assertEqual(r.rule_args("-4", RULE),
                         ("-4", "rule", "del", "priority", "10", "from", "all", "table", "55555"))

    def test_foreign_rule_rejected(self):
        for changes in ({"priority": 11}, {"fwmark": 1}, {"table": 254}, {"src": "10.0.0.0/8"}):
            with self.assertRaises(ValueError):
                r.rule_args("-4", dict(RULE, **changes))

    def test_throw_route(self):
        self.assertEqual(r.route_args("-4", THROW),
                         ("-4", "route", "del", "throw", "192.0.2.0/24", "table", "55555"))

    def test_gateway_selector(self):
        self.assertEqual(r.route_args("-4", VPN),
                         ("-4", "route", "del", "unicast", "0.0.0.0/1", "table", "55555",
                          "dev", "vpn", "via", "10.0.0.1"))

    def test_unexpected_route_rejected(self):
        for changes in ({"dev": "eth0"}, {"table": 254}, {"type": "blackhole"}, {"dst": "-help"}, {"multipath": []}):
            with self.assertRaises(ValueError):
                r.route_args("-4", dict(VPN, **changes))

    def test_subset_allows_partial_cleanup(self):
        r.validate_inventory(state([RULE], [LO]), state([RULE], [LO, VPN, THROW]))

    def test_new_route_refuses(self):
        with self.assertRaises(ValueError):
            r.validate_inventory(state([RULE], [LO, THROW]), state([RULE], [LO]))

    @patch.object(r, "read_private", return_value={"phase": "prepared"})
    @patch.object(r, "run_ip")
    def test_unconfirmed_refuses_mutation(self, run, read):
        self.assertFalse(r.recover(lambda: True))
        run.assert_not_called()

    @patch.object(r, "read_private", side_effect=FileNotFoundError)
    @patch.object(r, "run_ip")
    def test_missing_refuses_mutation(self, run, read):
        self.assertFalse(r.recover(lambda: True))
        run.assert_not_called()

    @patch.object(r, "read_private", return_value={"phase": "confirmed", "link": TAG})
    @patch.object(r.preflight, "processes", return_value="conflict")
    @patch.object(r, "run_ip")
    def test_competing_process_refuses(self, run, processes, read):
        self.assertFalse(r.recover(lambda: True))
        run.assert_not_called()

    @patch.object(r, "read_private", return_value={"phase": "confirmed", "link": TAG})
    @patch.object(r.preflight, "processes", return_value="clear")
    @patch.object(r.preflight, "units", return_value="clear")
    @patch.object(r, "link", return_value={"index": 124, "alias": ""})
    @patch.object(r, "run_ip")
    def test_replaced_interface_refuses(self, run, link, units, processes, read):
        self.assertFalse(r.recover(lambda: True))
        run.assert_not_called()

    @patch.object(r, "read_private", return_value={"phase": "confirmed", "link": TAG, "inventory": state([RULE], [LO])})
    @patch.object(r.preflight, "processes", return_value="clear")
    @patch.object(r.preflight, "units", return_value="clear")
    @patch.object(r, "link", return_value=TAG)
    @patch.object(r, "inventory", return_value=state([RULE], [LO, THROW]))
    @patch.object(r, "resolver_restore")
    @patch.object(r, "run_ip")
    def test_foreign_route_blocks_before_dns(self, run, restore, inv, link, units, processes, read):
        self.assertFalse(r.recover(lambda: True))
        run.assert_not_called()
        restore.assert_not_called()

    @patch.object(r, "resolver_read", return_value=(["new"], "old"))
    @patch.object(r.os, "open")
    def test_replaced_dns_refuses(self, op, read):
        self.assertFalse(r.resolver_restore({"dns_identity": ["original"], "dns_before": "old"}))
        op.assert_not_called()

    @patch.object(r, "resolver_read", return_value=(["same"], "foreign"))
    @patch.object(r.os, "open")
    def test_changed_dns_refuses(self, op, read):
        self.assertFalse(r.resolver_restore({"dns_identity": ["same"], "dns_before": "old", "dns_connected": "vpn"}))
        op.assert_not_called()

    @patch.object(r, "resolver_read", return_value=(["same"], "old"))
    @patch.object(r.os, "open")
    def test_already_restored_does_not_write(self, op, read):
        self.assertTrue(r.resolver_restore({"dns_identity": ["same"], "dns_before": "old"}))
        op.assert_not_called()

    def test_successful_targeted_recovery_order(self):
        current = state([RULE], [LO, VPN, THROW])
        present = [TAG]
        def mutate(*args):
            if args == ("link", "del", "dev", "vpn"):
                present.clear()
                current["-4"]["routes"].remove(VPN)
            elif args == r.route_args("-4", LO):
                current["-4"]["routes"].remove(LO)
            elif args == r.route_args("-4", THROW):
                current["-4"]["routes"].remove(THROW)
            elif args == r.rule_args("-4", RULE):
                current["-4"]["rules"].remove(RULE)
            else:
                raise AssertionError(args)
        def snapshot():
            return state(current["-4"]["rules"], current["-4"]["routes"])
        journal = {"phase": "confirmed", "link": TAG, "inventory": snapshot()}
        with patch.object(r, "read_private", return_value=journal), \
             patch.object(r.preflight, "processes", return_value="clear"), \
             patch.object(r.preflight, "units", return_value="clear"), \
             patch.object(r, "link", side_effect=lambda: present[0] if present else None), \
             patch.object(r, "inventory", side_effect=snapshot), \
             patch.object(r, "table_entries", side_effect=lambda family, rules: current[family]["rules" if rules else "routes"]), \
             patch.object(r, "resolver_restore", return_value=True), \
             patch.object(r, "run_ip", side_effect=mutate) as run:
            self.assertTrue(r.recover(lambda: True))
        self.assertEqual(run.call_args_list, [
            call("link", "del", "dev", "vpn"), call(*r.route_args("-4", LO)),
            call(*r.route_args("-4", THROW)), call(*r.rule_args("-4", RULE))])

    def test_iproute2_mtu_metrics(self):
        route = dict(VPN, metrics=[{"mtu": 1392}])
        self.assertEqual(r.route_args("-4", route), r.route_args("-4", VPN))
        with self.assertRaises(ValueError):
            r.validate_inventory(state([RULE], [route]), state([RULE], [VPN]))

    def test_unknown_metrics_refused(self):
        for metrics in ([{"mtu": 1392, "other": 1}], [{"mtu": "1392"}], [{"mtu": 0}], {"mtu": 1392}):
            with self.assertRaises(ValueError):
                r.route_args("-4", dict(VPN, metrics=metrics))


    def test_numeric_throw_host_selector(self):
        self.assertEqual(r.route_args("-4", {"type": "9", "dst": "192.0.2.1",
                                              "flags": [], "table": "55555"}),
                         ("-4", "route", "del", "throw", "192.0.2.1/32", "table", "55555"))
        self.assertEqual(r.route_args("-6", {"type": "1", "dst": "fd00::1",
                                              "dev": "vpn", "table": "55555", "metric": 1024}),
                         ("-6", "route", "del", "unicast", "fd00::1/128", "table", "55555",
                          "dev", "vpn", "metric", "1024"))

    def test_numeric_type_does_not_weaken_inventory_match(self):
        route = dict(THROW, type="9")
        with self.assertRaises(ValueError):
            r.validate_inventory(state([RULE], [route]), state([RULE], [THROW]))
        for kind in ("6", "7", "8", "10", 9, None, []):
            with self.assertRaises(ValueError):
                r.route_args("-4", dict(THROW, type=kind))

    def test_host_prefix_family_and_alignment(self):
        for destination in ("fd00::1", "192.0.2.1/24"):
            with self.assertRaises(ValueError):
                r.route_args("-4", dict(THROW, dst=destination))

    def test_cachyos_dual_stack_inventory_fixture(self):
        # Based on observed ip -j -N output; use synthetic addresses.
        # Explicit table dumps omit table, while table-all includes it.
        # The helper uses table-all, so attach that metadata to the fixture.
        v4 = [
            {"dst": "0.0.0.0/1", "gateway": "10.0.0.1", "dev": "vpn", "flags": [], "metrics": [{"mtu": 1392}]},
            {"dst": "default", "dev": "lo", "flags": []},
            {"dst": "10.0.0.1", "dev": "vpn", "scope": "253", "flags": [], "metrics": [{"mtu": 1392}]},
            {"dst": "128.0.0.0/1", "gateway": "10.0.0.1", "dev": "vpn", "flags": [], "metrics": [{"mtu": 1392}]},
            {"type": "9", "dst": "192.0.2.1", "flags": []},
            {"type": "9", "dst": "255.255.255.255", "flags": []},
        ]
        v6 = [dict(dst=dst, gateway="fd00::1", dev="vpn", metric=1024,
                   flags=[], metrics=[{"mtu": 1392}], pref="medium")
              for dst in ("::/3", "2000::/3", "fc00::/7")]
        v6 += [{"dst": "fd00::1", "dev": "vpn", "metric": 1024, "flags": [],
                "metrics": [{"mtu": 1392}], "pref": "medium"},
               {"dst": "default", "dev": "lo", "metric": 1024, "flags": [], "pref": "medium"}]
        rules = [{"priority": 0, "src": "all", "table": "255"},
                 {"priority": 10, "src": "all", "table": "55555"},
                 {"priority": 32766, "src": "all", "table": "254"}]
        def ip_objects(family, *args):
            if args == ("rule", "show"):
                return rules
            if args == ("route", "show", "table", "all"):
                return [dict(item, table="55555") for item in (v4 if family == "-4" else v6)]
            raise AssertionError(args)
        with patch.object(r.preflight, "ip_objects", side_effect=ip_objects):
            result = r.inventory()
        self.assertEqual(len(result["-4"]["routes"]), 6)
        self.assertEqual(len(result["-6"]["routes"]), 5)
        self.assertEqual(result["-4"]["routes"][4]["type"], "9")
        self.assertEqual(result["-4"]["rules"], [rules[1]])
        for family in r.FAMILIES:
            selectors = [r.route_args(family, item) for item in result[family]["routes"]]
            self.assertEqual(len(selectors), len(set(selectors)))
