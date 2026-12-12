import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import check_ITDdomains as checker


class MatchingTests(unittest.TestCase):
    def test_exact_parent_child_and_boundary(self):
        self.assertEqual(checker.match_kind("example.com", "example.com"), "exact")
        self.assertEqual(checker.match_kind("a.b.example.com", "example.com"), "parent")
        self.assertEqual(checker.match_kind("example.com", "api.example.com"), "child")
        self.assertIsNone(checker.match_kind("notexample.com", "example.com"))
        self.assertIsNone(checker.match_kind("example.com.evil", "example.com"))

    def test_leading_dot(self):
        self.assertEqual(checker.match_kind("example.ua", ".ua"), "parent")
        self.assertEqual(checker.match_kind("ua", ".ua"), "child")
        self.assertEqual(checker.match_kind("example.com", ".example.com"), "child")
        self.assertIsNone(checker.match_kind("notua", ".ua"))

    def test_normalization(self):
        self.assertEqual(checker.normalize_domain(" Example.COM. "), "example.com")
        self.assertEqual(checker.normalize_domain("пример.рф"), "xn--e1afmkfd.xn--p1ai")
        self.assertEqual(checker.normalize_domain(".UA", allow_leading_dot=True), ".ua")
        for value in ("https://example.com", "example..com", "192.0.2.1",
                      "192.0.2.0/24", "full:example.com", ".example.com"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                checker.normalize_domain(value)

    def test_parse_source(self):
        self.assertEqual(checker.parse_source(
            "# comment\n\nExample.COM.\nexample.com\n.ua\nfoo.net # note\n", "test"),
            {"example.com", ".ua", "foo.net"})
        for value in ("# empty", "full:example.com"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                checker.parse_source(value, "test")

    def test_compare_keeps_child_only_and_provenance(self):
        delta, duplicates, matches = checker.compare(
            ["img.clerk.com", "bits.media", "notclerk.com", "img.clerk.com",
             "example.com", "site.ua"],
            {"hodca": {"clerk.com", "example.com"},
             "inside": {"exchanger.bits.media", "example.com", ".ua"}})
        self.assertEqual(delta, ["bits.media", "notclerk.com"])
        self.assertEqual(duplicates, ["example.com", "img.clerk.com", "site.ua"])
        self.assertEqual(matches["bits.media"], [("inside", "exchanger.bits.media", "child")])
        self.assertEqual(matches["example.com"],
                         [("hodca", "example.com", "exact"), ("inside", "example.com", "exact")])

    def test_custom_ignores_ip_rules_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "custom.json"
            path.write_text(json.dumps({"rules": [
                {"domain_suffix": ["EXAMPLE.COM", "example.com"]},
                {"ip_cidr": ["192.0.2.0/24"]}]}), encoding="utf-8")
            self.assertEqual(checker.load_custom_domains(path), ["example.com"])

    def test_failed_download_preserves_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            delta = Path(tmp) / "delta.lst"
            duplicates = Path(tmp) / "duplicates.lst"
            for path in (delta, duplicates):
                path.write_text("previous.example\n", encoding="utf-8")
            with patch.object(checker, "OUTPUT_FILE", delta), \
                 patch.object(checker, "DUPLICATES_FILE", duplicates), \
                 patch.object(checker, "fetch_domains", side_effect=[{"example.com"}, OSError("offline")]):
                with self.assertRaises(OSError):
                    checker.main()
            for path in (delta, duplicates):
                self.assertEqual(path.read_text(encoding="utf-8"), "previous.example\n")


if __name__ == "__main__":
    unittest.main()
