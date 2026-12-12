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

    def test_runtime_and_package_versions_agree(self):
        from hideme_gui import __version__
        from hideme_gui.presentation import diagnostics
        root = Path(__file__).resolve().parents[1]
        self.assertIn("pkgver=" + __version__, (root / "PKGBUILD").read_text().splitlines())
        self.assertIn(f'version = "{__version__}"', (root / "pyproject.toml").read_text().splitlines())
        self.assertEqual(make_report(RuntimeError, None)["version"], __version__)
        for live in (True, False):
            self.assertTrue(diagnostics(live=live).startswith("hideme-gui " + __version__ + " ·"))

    def test_crash_allowlist_matches_frontend_only(self):
        from hideme_gui.crash import _MODULES
        from hideme_gui.install_check import FILES
        self.assertEqual(_MODULES, {Path(p).name for p in FILES
                                    if p.startswith("/usr/lib/hideme-gui/app/hideme_gui/")})

    def test_live_frames_redact_paths_and_values(self):
        from types import SimpleNamespace
        from hideme_gui import crash
        package = Path(crash.__file__).resolve().parent
        tb = None
        for path in (package / "settings.py", package / "tray.py", package / "dashboard.py",
                     package / "live_ui.py", package / "token_ops.py", package.parent / "tray.py"):
            frame = SimpleNamespace(f_code=SimpleNamespace(co_filename=str(path)), f_locals={"token": "secret"})
            tb = SimpleNamespace(tb_frame=frame, tb_lineno=42, tb_next=tb)
        report = make_report(type("PrivateExceptionName", (Exception,), {}), tb)
        self.assertEqual(report["exception"], "OtherError")
        self.assertEqual(report["frames"], [{"module": name, "line": 42} for name in
                         ("live_ui.py", "dashboard.py", "tray.py", "settings.py")])
        self.assertNotIn("secret", json.dumps(report))
        self.assertNotIn(str(package), json.dumps(report))
