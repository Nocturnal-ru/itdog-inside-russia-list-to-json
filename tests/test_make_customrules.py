import tempfile
import unittest
from pathlib import Path

from scripts.make_customrules import EXCLUDED_FILES, build


class BuildTests(unittest.TestCase):
    def test_domain_only_union(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "academic.lst").write_text(
                "# Comment\n\nEXAMPLE.com\nexample.com\nsub.example.com\n"
                "192.0.2.0/24\n2001:db8::/32\n", encoding="utf-8")
            (root / "mygeositeblock.lst").write_text(
                "example.com\nanother.example\n", encoding="utf-8")
            (root / "notion.lst").write_text("192.0.2.1\n", encoding="utf-8")
            for name in EXCLUDED_FILES:
                (root / name).write_text("excluded.example\n", encoding="utf-8")
            self.assertEqual(EXCLUDED_FILES, {
                "steam.lst", "youtube_narrow.lst", "mygeoipblock.lst", "metamy.lst"})
            self.assertEqual(build(root), {"version": 3, "rules": [
                {"domain_suffix": ["another.example", "example.com", "sub.example.com"]}]})

    def test_invalid_entry_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bad.lst").write_text("https://example.com/\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                build(root)

    def test_empty_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "notion.lst").write_text("# Comment\n192.0.2.1\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                build(root)


if __name__ == "__main__":
    unittest.main()
