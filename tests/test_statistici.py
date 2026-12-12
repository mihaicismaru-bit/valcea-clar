import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("enrich_metadata", ROOT / "scripts" / "enrich_metadata.py")
em = importlib.util.module_from_spec(spec)
spec.loader.exec_module(em)

TOKEN = "0123456789abcdef0123456789abcdef"


class StatisticiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.out = base / "_site"
        self.content = base / "content"
        (self.out / "stiri" / "x").mkdir(parents=True)
        self.content.mkdir()
        (self.out / "index.html").write_text("<html><body>a</body></html>", encoding="utf-8")
        (self.out / "stiri" / "x" / "index.html").write_text("<html><body>b</body></html>", encoding="utf-8")
        (self.out / "vechi.html").write_text(
            '<html><head><meta http-equiv="refresh" content="0"></head><body></body></html>', encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_with(self, token, preview=False):
        (self.content / "site.json").write_text(
            json.dumps({"statistici": {"cloudflare_token": token}}), encoding="utf-8")
        with mock.patch.object(em, "OUT", self.out), mock.patch.object(em, "CONTENT", self.content), \
                mock.patch.object(em, "PREVIEW", preview):
            return em.add_analytics()

    def test_off_without_token(self):
        self.assertEqual(self.run_with(""), 0)
        self.assertNotIn("cloudflareinsights", (self.out / "index.html").read_text(encoding="utf-8"))

    def test_tags_real_pages_once_and_skips_redirects(self):
        self.assertEqual(self.run_with(TOKEN), 2)
        self.assertEqual(self.run_with(TOKEN), 0)
        home = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertEqual(home.count("static.cloudflareinsights.com/beacon.min.js"), 1)
        self.assertIn(TOKEN, home)
        self.assertNotIn("cloudflareinsights", (self.out / "vechi.html").read_text(encoding="utf-8"))

    def test_preview_builds_are_not_counted(self):
        self.assertEqual(self.run_with(TOKEN, preview=True), 0)

    def test_rejects_malformed_token(self):
        with self.assertRaises(SystemExit):
            self.run_with('x" onload="alert(1)')


if __name__ == "__main__":
    unittest.main()
