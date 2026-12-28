"""Test reviewed translation baselines without touching real sources."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import translations


class TranslationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.content = self.root / "content"
        self.content.mkdir()

    def write(self, lang, data):
        (self.content / f"README.{lang}.md").write_bytes(data)

    def status(self, pages, baseline):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = translations.status(pages, baseline, ("en", "fr"))
        return code, out.getvalue()

    def test_newline_normalization(self):
        self.write("en", b"# Home\r\n\r\nText\r\n")
        old = translations.discover(self.root)
        self.write("en", b"# Home\n\nText\n")
        self.assertEqual(old, translations.discover(self.root))

    def test_status_changes(self):
        self.write("en", b"# Home")
        pages = translations.discover(self.root)
        code, message = self.status(pages, {})
        self.assertEqual(code, 1)
        self.assertIn("missing: fr", message)
        self.write("fr", b"# Accueil")
        baseline = translations.discover(self.root)
        self.assertEqual(self.status(baseline, baseline)[0], 0)
        self.write("en", b"# Changed")
        code, message = self.status(translations.discover(self.root), baseline)
        self.assertEqual(code, 1)
        self.assertIn("modified: en", message)
        self.assertIn("review required", message)
        (self.content / "README.fr.md").unlink()
        self.assertIn("removed: fr", self.status(translations.discover(self.root), baseline)[1])

    def test_sync(self):
        self.write("en", b"# Home")
        args = ["translations.py", "--root", str(self.root), "sync", "."]
        with patch("sys.argv", args), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(translations.main(), 2)
        self.write("fr", b"# Accueil")
        with patch("sys.argv", args), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(translations.main(), 0)
        path = self.root / "translation/sync.json"
        self.assertEqual(translations.load(path), translations.discover(self.root))
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["version"], 1)
        self.assertFalse(path.with_suffix(".tmp").exists())


if __name__ == "__main__":
    unittest.main()
