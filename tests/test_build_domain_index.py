import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_domain_index import AGGREGATES, OWN_REPO, UPSTREAM_REPO, build_index, parse_list


class IndexTests(unittest.TestCase):
    def test_list_preserves_lines_comments_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "test.lst"
            path.write_text("# Service\nexample.com\nsub.example.com # note\n\n"
                            "example.com\n192.0.2.0/24\n.ua\nfull:host.net\n"
                            "regexp:foo.*\n", encoding="utf-8")
            rows, skipped = parse_list(path, root, "own", OWN_REPO)
            self.assertEqual([r["line"] for r in rows], [2, 3, 5, 7, 8])
            self.assertEqual([r["domain"] for r in rows],
                             ["example.com", "sub.example.com", "example.com", ".ua", "host.net"])
            self.assertEqual(rows[1]["comment"], "Service · note")
            self.assertEqual(rows[2]["comment"], "")
            self.assertEqual(rows[-1]["kind"], "exact")
            self.assertEqual(skipped, {"ip": 1, "unsupported": 1})

    def test_all_groups_and_empty_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            own, up = Path(tmp) / "own", Path(tmp) / "up"
            for root, relative, content in [
                (own, "cats/steam.lst", "steam.example\n"),
                (own, "cats/academic.lst", "# Service\nexample.com\n"),
                (own, "custom-rules.json", json.dumps({"version": 3, "rules": [
                    {"domain_suffix": ["example.com"]}]}, indent=2)),
                (up, "Categories/hodca.lst", "example.com\n"),
                (up, "Services/youtube.lst", "video.example\n"),
                (up, "src/empty.lst", ""),
                (up, "src/other.lst", "src.example\n"),
                *[(up, path, "aggregate.example\n") for path in AGGREGATES],
            ]:
                p = root / relative
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding="utf-8")
            data = build_index(own, up, "a" * 40, "b" * 40)
            self.assertEqual(set(r["group"] for r in data["entries"]),
                             {"own", "custom", "upstream", "sources", "inside", "outside", "ukraine"})
            self.assertEqual(len(data["files"]), 10)
            self.assertEqual(data["revisions"][UPSTREAM_REPO], "b" * 40)
            self.assertTrue(any(r["path"] == "cats/steam.lst" for r in data["entries"]))
            self.assertIsNotNone(next(r for r in data["entries"] if r["group"] == "custom")["line"])


if __name__ == "__main__":
    unittest.main()
