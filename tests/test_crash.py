import json
import stat
import tempfile
import unittest
from pathlib import Path

from hideme_gui.crash import make_report, write_report


class CrashTests(unittest.TestCase):
    def test_report_no_exception_message(self):
        try:
            raise ValueError("password=secret")
        except ValueError as exc:
            report = make_report(type(exc), exc.__traceback__)
        serialized = json.dumps(report)
        self.assertNotIn("secret", serialized)
        self.assertNotIn(str(Path(__file__).resolve()), serialized)
        self.assertEqual(report["exception"], "ValueError")

    def test_report_private_and_replaced(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / "reports"
            write_report({"version": "old"}, directory)
            write_report({"version": "new"}, directory)
            path = directory / "crash.json"
            self.assertEqual(json.loads(path.read_text()), {"version": "new"})
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(list(directory.iterdir()), [path])
