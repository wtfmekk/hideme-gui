import os
from pathlib import Path
import tempfile
import unittest

from hideme_gui import dns_guard as d


class DnsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.resolver = self.root / "resolv.conf"
        self.baseline = self.root / "baseline"
        self.resolver.write_text("nameserver 192.0.2.1\n")

    def prepare(self):
        return d.prepare(self.baseline, self.resolver)

    def verify(self):
        return d.verify_and_clear(self.baseline, self.resolver, owner=os.getuid())

    def test_match_removes_baseline(self):
        self.assertTrue(self.prepare())
        self.assertEqual(self.baseline.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("nameserver", self.baseline.read_text())
        self.assertEqual(self.verify(), "match")
        self.assertFalse(self.baseline.exists())
        self.assertEqual(self.verify(), "absent")

    def test_mismatch_retains_original(self):
        self.assertTrue(self.prepare())
        old = self.baseline.read_bytes()
        self.resolver.write_text("changed")
        self.assertEqual(self.verify(), "mismatch")
        self.assertFalse(self.prepare())
        self.assertEqual(self.baseline.read_bytes(), old)

    def test_missing_resolver(self):
        self.prepare()
        self.resolver.unlink()
        self.assertEqual(self.verify(), "unknown")
        self.assertTrue(self.baseline.exists())

    def test_symlink_baseline_rejected(self):
        self.baseline.symlink_to(self.resolver)
        self.assertFalse(self.prepare())
        self.assertEqual(self.verify(), "unknown")

    def test_symlink_resolver_supported(self):
        target = self.root / "managed"
        self.resolver.rename(target)
        self.resolver.symlink_to(target)
        self.assertTrue(self.prepare())
        self.assertEqual(self.verify(), "match")

    def test_invalid_baseline_retained(self):
        self.prepare()
        self.baseline.write_text("garbage")
        self.assertEqual(self.verify(), "unknown")
        self.assertTrue(self.baseline.exists())

    def test_oversize_resolver_refused(self):
        self.resolver.write_bytes(b"x" * (d.LIMIT + 1))
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertFalse(self.baseline.exists())
