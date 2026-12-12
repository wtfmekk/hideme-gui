import importlib.machinery
import importlib.util
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from hideme_gui.install_check import FILES, check_file

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("status_launcher", str(ROOT / "packaging/polkit/status-helper"))
spec = importlib.util.spec_from_loader(loader.name, loader)
launcher = importlib.util.module_from_spec(spec)
loader.exec_module(launcher)


class LauncherTests(unittest.TestCase):
    @patch.object(launcher.os, "geteuid", return_value=1000)
    @patch.object(launcher, "trusted_path")
    def test_unprivileged_denied_before_import(self, trusted, uid):
        self.assertEqual(launcher.launch(), 2)
        trusted.assert_not_called()

    @patch.object(launcher.os, "geteuid", return_value=0)
    @patch.object(launcher.sys, "argv", ["status-helper", "connect"])
    @patch.object(launcher, "trusted_path")
    def test_arguments_rejected_before_import(self, trusted, uid):
        self.assertEqual(launcher.launch(), 2)
        trusted.assert_not_called()

    @patch.object(launcher.os, "geteuid", return_value=0)
    @patch.object(launcher.sys, "argv", ["status-helper"])
    @patch.object(launcher.sys, "flags", type("Flags", (), {"isolated": 1, "no_site": 0})())
    @patch.object(launcher, "trusted_path")
    def test_requires_no_site(self, trusted, uid):
        self.assertEqual(launcher.launch(), 2)
        trusted.assert_not_called()

    @patch.object(launcher.os, "lstat")
    def test_trusted_path_rejects_symlink(self, lstat):
        lstat.return_value = type("Info", (), {"st_mode": stat.S_IFLNK | 0o777, "st_uid": 0})()
        self.assertFalse(launcher.trusted_path("/usr/lib/hideme-gui/private", True))

    @patch.object(launcher.os, "lstat")
    def test_trusted_path_rejects_writable_directory(self, lstat):
        lstat.return_value = type("Info", (), {"st_mode": stat.S_IFDIR | 0o777, "st_uid": 0})()
        self.assertFalse(launcher.trusted_path("/usr/lib/hideme-gui/private", True))

    @patch.object(launcher.os, "lstat")
    def test_trusted_path_rejects_nonroot_owner(self, lstat):
        lstat.return_value = type("Info", (), {"st_mode": stat.S_IFDIR | 0o755, "st_uid": 1000})()
        self.assertFalse(launcher.trusted_path("/usr/lib/hideme-gui/private", True))


class InstallationTests(unittest.TestCase):
    @patch("hideme_gui.install_check.Path.lstat")
    def test_valid_file(self, lstat):
        directory = type("Info", (), {"st_mode": stat.S_IFDIR | 0o755, "st_uid": 0})()
        file = type("Info", (), {"st_mode": stat.S_IFREG | 0o644, "st_uid": 0})()
        path = Path("/usr/lib/example")
        lstat.side_effect = [directory] * len(path.parents) + [file]
        self.assertEqual(check_file(path, 0o644), "OK")

    @patch("hideme_gui.install_check.Path.lstat")
    def test_unsafe_parent(self, lstat):
        lstat.return_value = type("Info", (), {"st_mode": stat.S_IFDIR | 0o777, "st_uid": 0})()
        self.assertEqual(check_file("/usr/lib/example", 0o644), "unsafe directory")

    @patch("hideme_gui.install_check.Path.lstat", side_effect=FileNotFoundError)
    def test_missing(self, lstat):
        self.assertEqual(check_file("/usr/lib/example", 0o644), "missing or inaccessible")

    @patch("hideme_gui.install_check.Path.lstat")
    def test_wrong_file_mode(self, lstat):
        directory = type("Info", (), {"st_mode": stat.S_IFDIR | 0o755, "st_uid": 0})()
        file = type("Info", (), {"st_mode": stat.S_IFREG | 0o666, "st_uid": 0})()
        path = Path("/usr/lib/example")
        lstat.side_effect = [directory] * len(path.parents) + [file]
        self.assertEqual(check_file(path, 0o644), "incorrect ownership or mode")

    def test_manifest(self):
        self.assertEqual(FILES["/usr/lib/hideme-gui/status-helper"], 0o755)
        self.assertEqual(FILES["/usr/lib/hideme-gui/private/hideme_gui/backend.py"], 0o644)
        pkg = (ROOT / "PKGBUILD").read_text()
        self.assertEqual(FILES["/usr/lib/hideme-gui/app/hideme_gui/tray.py"], 0o644)
        self.assertIn("tray.py", pkg.split("for module in ", 1)[1].split("; do", 1)[0].split())
        self.assertEqual(FILES["/usr/lib/hideme-gui/app/hideme_gui/settings.py"], 0o644)
        self.assertIn("settings.py", pkg.split("for module in ", 1)[1].split("; do", 1)[0].split())
        self.assertIn('source=()', pkg)
        self.assertIn('unittest discover', pkg)
        self.assertIn('git -C "$startdir" archive', pkg)
        self.assertNotIn('systemctl', pkg)
