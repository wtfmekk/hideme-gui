import io
import unittest

from hideme_gui.simulation import Scenario, SimulatedService
from hideme_gui.simulation_log import terminal_logger
from hideme_gui.workflow import CONNECT, PENDING, Stage, Workflow


class TerminalLogTests(unittest.TestCase):
    def run_flow(self, scenario, service=None):
        output = io.StringIO()
        logger = terminal_logger(output, enabled=True)
        flow = Workflow(service or SimulatedService(scenario), logger=logger)
        flow.start("free-de")
        self.finish(flow)
        return flow, output

    def finish(self, flow):
        for _ in range(30):
            if flow.stage not in PENDING:
                return
            flow.step(flow.generation)
        self.fail("Simulation did not terminate")

    def test_noninteractive_default_quiet(self):
        output = io.StringIO()
        self.assertIsNone(terminal_logger(output))
        self.assertEqual(output.getvalue(), "")

    def test_interactive_default_enabled(self):
        class Terminal(io.StringIO):
            def isatty(self):
                return True
        output = Terminal()
        terminal_logger(output).info("Ready")
        self.assertRegex(output.getvalue(), r"\d{2}:\d{2}:\d{2} \[SIM\] INFO Ready")

    def test_success_and_cleanup(self):
        flow, output = self.run_flow(Scenario.SUCCESS)
        flow.stop()
        self.finish(flow)
        log = output.getvalue()
        for message in ("server=free-de", "GET /state -> clean", "POST /configuration -> configured",
                        "GET /connect -> connected", "GET /destroy -> clean",
                        "Simulated cleanup confirmed"):
            self.assertIn(message, log)
        self.assertEqual(flow.stage, Stage.IDLE)

    def test_renewal_and_retry(self):
        flow, output = self.run_flow(Scenario.RENEW)
        log = output.getvalue()
        self.assertIn("Authentication rejected", log)
        self.assertIn("Token renewal: accepted", log)
        self.assertEqual(log.count("Request: GET /connect"), 2)
        self.assertEqual(flow.stage, Stage.CONNECTED)

    def test_recovery_warning(self):
        flow, output = self.run_flow(Scenario.CLEANUP_FAIL)
        self.assertIn("WARNING", output.getvalue())
        self.assertIn("Cleanup not confirmed", output.getvalue())
        self.assertEqual(flow.stage, Stage.RECOVERY)

    def test_missing_token_logged_without_connect(self):
        flow, output = self.run_flow(Scenario.MISSING)
        self.assertIn("Token readiness: unavailable", output.getvalue())
        self.assertNotIn("Request: GET /connect", output.getvalue())
        self.assertEqual(flow.stage, Stage.ERROR)

    def test_raw_payload_and_error_never_logged(self):
        class SecretService(SimulatedService):
            def request(self, request):
                if request == CONNECT:
                    return 200, {"error": {"code": "connect", "message": "PRIVATE_SECRET"}}
                status, payload = super().request(request)
                payload["privateKey"] = "PRIVATE_SECRET"
                return status, payload
        flow, output = self.run_flow(Scenario.SUCCESS, SecretService())
        self.assertNotIn("PRIVATE_SECRET", output.getvalue())
        self.assertIn("Service request failed", output.getvalue())
        self.assertEqual(flow.stage, Stage.ERROR)

    def test_canceled_stale_callback_quiet(self):
        output = io.StringIO()
        flow = Workflow(SimulatedService(), logger=terminal_logger(output, enabled=True))
        generation = flow.start("free-de")
        flow.stop()
        before = output.getvalue()
        self.assertFalse(flow.step(generation))
        self.assertEqual(output.getvalue(), before)
        self.assertIn("Stopped before tunnel request", before)
