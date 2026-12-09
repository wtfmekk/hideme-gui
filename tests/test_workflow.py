import json
import unittest

from hideme_gui.backend import BackendError, ErrorKind
from hideme_gui.simulation import Scenario, SimulatedService
from hideme_gui.workflow import (
    CONNECT, DESTROY, STATE, PENDING, Stage, Workflow,
    configuration_request, decode_reply,
)


class ContractTests(unittest.TestCase):
    def test_fixed_configuration(self):
        req = configuration_request("free-de")
        self.assertEqual((req.method, req.path), ("POST", "/configuration"))
        self.assertEqual(json.loads(req.body), {"Rest": {"Host": "free-de.hideservers.net"}})

    def test_reject_arbitrary_server(self):
        for host in ("https://example.com", "free-de.hideservers.net", "../secret", ""):
            with self.assertRaises(ValueError):
                configuration_request(host)

    def test_nested_401(self):
        with self.assertRaises(BackendError) as cm:
            decode_reply(CONNECT, 200, {"error": {"code": "connect", "message": "bad HTTP status 401"}})
        self.assertEqual(cm.exception.kind, ErrorKind.AUTH)

    def test_other_errors_not_auth(self):
        for status, payload in ((403, {}), (200, {"error": {"code": "connect", "message": "secret 401"}})):
            with self.assertRaises(BackendError) as cm:
                decode_reply(CONNECT, status, payload)
            self.assertNotEqual(cm.exception.kind, ErrorKind.AUTH)
            self.assertNotIn("secret", str(cm.exception))

    def test_redacted_state(self):
        self.assertEqual(decode_reply(STATE, 200, {"result": {"code": "connected", "sessionToken": "secret"}}), "connected")

    def test_strict_configuration_result(self):
        with self.assertRaises(BackendError):
            decode_reply(configuration_request("free-fi"), 200, {"result": 1})


class WorkflowTests(unittest.TestCase):
    def new(self, scenario):
        service = SimulatedService(scenario)
        flow = Workflow(service)
        flow.start("free-de")
        return flow, service

    def finish(self, flow):
        for _ in range(30):
            if flow.stage not in PENDING:
                return
            self.assertTrue(flow.step(flow.generation))
        self.fail("Workflow did not terminate")

    def test_success_and_disconnect(self):
        f, s = self.new(Scenario.SUCCESS)
        self.finish(f)
        self.assertEqual(f.stage, Stage.CONNECTED)
        self.assertEqual(s.calls, ["/state", "token_check", "/configuration", "/connect"])
        f.stop()
        self.finish(f)
        self.assertEqual(f.stage, Stage.IDLE)
        self.assertEqual(f.route_state, "clean")
        self.assertEqual(s.calls[-2:], ["/destroy", "/state"])

    def test_missing_token_no_network_mutation(self):
        f, s = self.new(Scenario.MISSING)
        self.finish(f)
        self.assertEqual(f.stage, Stage.ERROR)
        self.assertEqual(s.calls, ["/state", "token_check"])

    def test_renew_once_after_cleanup(self):
        f, s = self.new(Scenario.RENEW)
        self.finish(f)
        self.assertEqual(f.stage, Stage.CONNECTED)
        self.assertEqual((s.connects, s.renewals, s.destroys), (2, 1, 1))
        self.assertEqual(s.calls[4:7], ["/destroy", "/state", "token_renew"])

    def test_renew_rejected(self):
        f, s = self.new(Scenario.REJECT)
        self.finish(f)
        self.assertEqual(f.stage, Stage.ERROR)
        self.assertEqual((s.connects, s.renewals), (1, 1))
        self.assertEqual(f.route_state, "clean")

    def test_second_rejection_no_loop(self):
        f, s = self.new(Scenario.REJECT_TWICE)
        self.finish(f)
        self.assertEqual(f.stage, Stage.ERROR)
        self.assertEqual((s.connects, s.renewals, s.destroys), (2, 1, 2))

    def test_timeout_cleanup_no_renewal(self):
        f, s = self.new(Scenario.TIMEOUT)
        self.finish(f)
        self.assertEqual(f.stage, Stage.ERROR)
        self.assertEqual((s.destroys, s.renewals), (1, 0))
        self.assertEqual(f.route_state, "clean")

    def test_cleanup_failure_requires_recovery(self):
        f, s = self.new(Scenario.CLEANUP_FAIL)
        self.finish(f)
        self.assertEqual(f.stage, Stage.RECOVERY)
        self.assertEqual(f.route_state, "routed")
        with self.assertRaises(BackendError):
            f.start("free-de")
        f.stop()
        self.finish(f)
        self.assertEqual(f.stage, Stage.IDLE)
        self.assertEqual(f.route_state, "clean")

    def test_lost_cleanup_reply_verified(self):
        f, s = self.new(Scenario.LOST_CLEANUP)
        self.finish(f)
        self.assertEqual(f.stage, Stage.ERROR)
        self.assertEqual(f.route_state, "clean")
        self.assertEqual(s.calls[-2:], ["/destroy", "/state"])

    def test_unavailable_cleanup_state(self):
        f, s = self.new(Scenario.STATUS_FAIL)
        self.finish(f)
        self.assertEqual(f.stage, Stage.RECOVERY)
        self.assertEqual(f.route_state, "unknown")

    def test_existing_session_not_destroyed(self):
        f, s = self.new(Scenario.BUSY)
        self.finish(f)
        self.assertEqual(f.stage, Stage.ERROR)
        self.assertEqual(s.calls, ["/state"])

    def test_config_failure_does_not_connect(self):
        f, s = self.new(Scenario.BAD_CONFIG)
        self.finish(f)
        self.assertEqual(f.stage, Stage.ERROR)
        self.assertEqual(s.connects, 0)
        self.assertEqual(s.destroys, 0)

    def test_forbidden_does_not_renew(self):
        f, s = self.new(Scenario.FORBIDDEN)
        self.finish(f)
        self.assertEqual(f.stage, Stage.ERROR)
        self.assertEqual(s.renewals, 0)

    def test_cancel_preflight_stale_callback(self):
        f, s = self.new(Scenario.SUCCESS)
        generation = f.generation
        f.stop()
        self.assertFalse(f.step(generation))
        self.assertEqual(s.calls, [])
        self.assertEqual(f.route_state, "unknown")

    def test_cancel_after_configuration(self):
        f, s = self.new(Scenario.SUCCESS)
        for _ in range(3):
            f.step(f.generation)
        self.assertEqual(f.stage, Stage.CONNECT)
        f.stop()
        self.assertEqual(f.stage, Stage.IDLE)
        self.assertEqual(s.connects, 0)

    def test_cancel_before_renewal(self):
        f, s = self.new(Scenario.RENEW)
        for _ in range(6):
            f.step(f.generation)
        self.assertEqual(f.stage, Stage.RENEW)
        f.stop()
        self.assertEqual(s.renewals, 0)
        self.assertEqual(f.stage, Stage.IDLE)

    def test_cancel_during_pending_cleanup(self):
        f, s = self.new(Scenario.RENEW)
        for _ in range(4):
            f.step(f.generation)
        self.assertEqual(f.stage, Stage.CLEANUP)
        old = f.generation
        f.stop()
        self.assertFalse(f.step(old))
        self.finish(f)
        self.assertEqual(f.stage, Stage.IDLE)
        self.assertEqual(s.renewals, 0)
