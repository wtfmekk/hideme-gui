import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from hideme_gui.settings import DEFAULTS, Preferences


class SettingsTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict("os.environ", {"XDG_CONFIG_HOME": directory.name})
        env.start()
        self.addCleanup(env.stop)
        self.prefs = Preferences()

    def test_defaults_without_writes(self):
        self.assertEqual(self.prefs.values, dict(minimise=True, close=True, start_hidden=False,
                                                notifications=True, remember=True, confirm=True))
        self.assertFalse(self.prefs.path.exists())
        self.assertFalse(self.prefs.login_state())

    def test_validated_round_trip(self):
        self.prefs.save(dict(close=False, confirm="false", server="free-fr", password="secret"))
        self.assertEqual(Preferences().values, dict(DEFAULTS, close=False, server="free-fr"))
        self.assertNotIn("secret", self.prefs.path.read_text())
        self.assertEqual(self.prefs.path.stat().st_mode & 0o777, 0o600)

    def test_malformed_file_falls_back(self):
        self.prefs.path.parent.mkdir()
        for raw in ("{", "[]", '{"server":[]}', '{"server":"untrusted","notifications":0}'):
            self.prefs.path.write_text(raw)
            self.assertEqual(Preferences().values, DEFAULTS)

    def test_forget_immediately_and_ignore_future_selections(self):
        self.prefs.select("free-de")
        self.prefs.select(None)
        self.assertEqual(Preferences().values["server"], "free-de")
        self.prefs.save(dict(self.prefs.values, remember=False))
        self.prefs.select("free-fr")
        self.assertNotIn("server", json.loads(self.prefs.path.read_text()))

    def test_login_is_explicit_and_fixed(self):
        self.prefs.save(DEFAULTS, login=True)
        self.assertTrue(Preferences().login_state())
        self.assertIn("Exec=/usr/bin/hideme-gui --live", self.prefs.login.read_text().splitlines())
        self.prefs.select("free-de")
        self.assertTrue(self.prefs.login_state())
        self.prefs.save(DEFAULTS, login=False)
        self.assertFalse(self.prefs.login.exists())

    def test_preserve_foreign_entry(self):
        self.prefs.login.parent.mkdir()
        self.prefs.login.write_text("custom")
        self.assertIsNone(self.prefs.login_state())
        for value in (True, False):
            with self.assertRaises(FileExistsError):
                self.prefs.save(DEFAULTS, login=value)
        self.assertEqual(self.prefs.login.read_text(), "custom")

    def test_preserve_symlink(self):
        self.prefs.login.parent.mkdir()
        self.prefs.login.symlink_to(self.prefs.path)
        with self.assertRaises(FileExistsError):
            self.prefs.set_login(True)
        self.assertTrue(self.prefs.login.is_symlink())

    def test_failed_replace_rolls_back_login(self):
        self.prefs.select("free-de")
        with patch("pathlib.Path.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.prefs.save(dict(DEFAULTS, close=False), login=True)
        self.assertEqual(Preferences().values, dict(DEFAULTS, server="free-de"))
        self.assertFalse(self.prefs.login.exists())
