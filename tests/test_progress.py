import io
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch, call

from hideme_gui import live_ops as o
from hideme_gui import live_protocol as p
from hideme_gui import live_client as c

STOPPED = ("inactive", "dead", 0)
CLEAR = {"token": "present_unverified", "checks": dict.fromkeys(o.KEYS, "clear")}


class ProgressTests(unittest.TestCase):
    def test_chunked_frames(self):
        reader = p.ProgressReader()
        frame = p.progress_frame("configure")
        self.assertEqual(reader.feed(frame[:9]), [])
        self.assertEqual(reader.feed(frame[9:] + p.progress_frame("connect")),
                         ["configure", "connect"])

    def test_raw_diagnostics_never_returned(self):
        reader = p.ProgressReader()
        data = (b"private token and IP\nHIDEME_GUI_STAGE connect extra\n"
                b"HIDEME_GUI_STAGE unknown\nHIDEME_GUI_STAGE \xff\n"
                b'{"version":1,"result":"connected"}\n' + p.progress_frame("prepare"))
        self.assertEqual(reader.feed(data), ["prepare"])

    def test_oversized_line_discarded_until_newline(self):
        reader = p.ProgressReader()
        self.assertEqual(reader.feed(b"x" * 5000), [])
        self.assertEqual(reader.partial, b"")
        self.assertEqual(reader.feed(p.progress_frame("connect") + p.progress_frame("journal")),
                         ["journal"])

    def test_unterminated_frame_is_not_an_event(self):
        self.assertEqual(p.ProgressReader().feed(p.progress_frame("connect")[:-1]), [])

    def test_events_are_bounded(self):
        reader = p.ProgressReader()
        events = reader.feed(p.progress_frame("connect") * 100)
        self.assertEqual(len(events), p.MAX_PROGRESS_EVENTS)
        self.assertEqual(reader.feed(p.progress_frame("journal")), [])

    def test_unknown_stage_not_emitted(self):
        with self.assertRaises(ValueError):
            p.progress_frame("private")

    def test_progress_does_not_decode_as_final(self):
        self.assertEqual(c.decode_result(0, p.progress_frame("connect")), "unavailable")
        self.assertEqual(c.decode_result(0, b'{"version":1,"result":"connected"}'), "connected")

    @patch.object(o, "_progress_enabled", True)
    @patch.object(o.select, "select", return_value=([], [2], []))
    @patch.object(o.os, "write", side_effect=BrokenPipeError)
    def test_broken_progress_pipe_does_not_raise(self, write, ready):
        o.emit_progress("connect")
        write.assert_called_once_with(2, p.progress_frame("connect"))

    @patch.object(o, "_progress_enabled", True)
    @patch.object(o.select, "select", return_value=([], [], []))
    @patch.object(o.os, "write")
    def test_unwritable_pipe_is_skipped(self, write, ready):
        o.emit_progress("connect")
        write.assert_not_called()

    @patch.object(o, "_progress_enabled", False)
    @patch.object(o.os, "write")
    def test_direct_calls_do_not_emit_frames(self, write):
        o.emit_progress("connect")
        write.assert_not_called()

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value=CLEAR)
    @patch.object(o.dns_guard, "prepare", return_value=True)
    @patch.object(o.recovery, "pending", return_value=False)
    @patch.object(o.recovery, "prepare", return_value=True)
    @patch.object(o.recovery, "confirm")
    @patch.object(o, "systemctl", return_value=subprocess.CompletedProcess([], 0))
    @patch.object(o, "request", side_effect=["clean", True, "connected", "connected"])
    @patch.object(o, "emit_progress")
    def test_actual_success_sequence(self, emit, request, ctl, confirm, prepare, pending, dns, snap, info):
        self.assertEqual(o.connect("free-us"), "connected")
        self.assertEqual(emit.call_args_list, [call(stage) for stage in (
            "preflight", "prepare", "start", "initial_state", "configure",
            "connect", "connected_state", "journal")])

    @patch.object(o, "unit_info", return_value=STOPPED)
    @patch.object(o, "snapshot", return_value=CLEAR)
    @patch.object(o.dns_guard, "prepare", return_value=True)
    @patch.object(o.recovery, "pending", return_value=False)
    @patch.object(o.recovery, "prepare", return_value=True)
    @patch.object(o, "systemctl", return_value=subprocess.CompletedProcess([], 0))
    @patch.object(o, "request", side_effect=["clean", True, TimeoutError])
    @patch.object(o, "cleanup", return_value=True)
    @patch.object(o.dns_guard, "verify_and_clear", return_value="match")
    @patch.object(o.recovery, "clear")
    @patch.object(o, "emit_progress")
    def test_failed_connection_reports_rollback(self, emit, clear, dns, cleanup, request, ctl,
                                                prepare, pending, baseline, snap, info):
        self.assertEqual(o.connect("free-us"), "failed_at_connect")
        self.assertEqual(emit.call_args_list, [call(stage) for stage in (
            "preflight", "prepare", "start", "initial_state", "configure", "connect",
            "rollback", "verify_dns")])
        cleanup.assert_called_once_with(force_stop=True, allow_recovery=False)

    @patch.object(o, "unit_info", return_value=("active", "running", 12))
    @patch.object(o, "emit_progress")
    def test_blocked_preflight_has_no_later_stages(self, emit, info):
        self.assertEqual(o.connect("free-us"), "blocked")
        emit.assert_called_once_with("preflight")

    def test_cli_drains_both_streams_and_keeps_final_result(self):
        script = ("import os; os.write(2, b'private\\nHIDEME_GUI_STAGE connect\\n'); "
                  "os.write(1, b'{\"version\":1,\"result\":\"connected\"}\\n')")
        seen = []
        with patch.object(c, "COMMAND", (sys.executable, "-c", script)):
            self.assertEqual(c.run_with_progress([], seen.append), "connected")
        self.assertEqual(seen, ["connect"])

    def test_cli_rejects_oversized_final_without_deadlock(self):
        script = ("import os; os.write(1, b'x' * 100000); "
                  "os.write(2, b'HIDEME_GUI_STAGE connect\\n')")
        seen = []
        with patch.object(c, "COMMAND", (sys.executable, "-c", script)):
            self.assertEqual(c.run_with_progress([], seen.append), "unavailable")
        self.assertEqual(seen, ["connect"])

    def test_pkexec_errors_after_progress_are_uncertain(self):
        for code in (126, 127):
            script = ("import sys; print('HIDEME_GUI_STAGE status', file=sys.stderr); "
                      f"sys.exit({code})")
            seen = []
            with patch.object(c, "COMMAND", (sys.executable, "-c", script)):
                self.assertEqual(c.run_with_progress([], seen.append), "unavailable")
            self.assertEqual(seen, ["status"])

    def test_launch_results_are_local_only(self):
        for code, name in ((126, "dismissed"), (127, "authorization_failed")):
            self.assertEqual(c.decode_result(code, b"secret"), name)
            self.assertNotIn("secret", c.MESSAGES[name])
            raw = ('{"version":1,"result":"' + name + '"}').encode()
            self.assertEqual(c.decode_result(0, raw), "unavailable")
