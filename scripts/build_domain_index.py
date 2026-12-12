#!/usr/bin/env python3
"""Build a static, source-preserving domain index from two checked-out repos."""
import argparse
from datetime import datetime, timezone
import ipaddress
import json
from pathlib import Path
import subprocess

from check_ITDdomains import normalize_domain

ROOT = Path(__file__).resolve().parent.parent
OWN_REPO = "Nocturnal-ru/itdog-inside-russia-list-to-json"
UPSTREAM_REPO = "itdoginfo/allow-domains"
AGGREGATES = {
    "Russia/inside-raw.lst": "inside",
    "Russia/outside-raw.lst": "outside",
    "Ukraine/inside-raw.lst": "ukraine",
}


def revision(root: Path) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()


def parse_list(path: Path, root: Path, group: str, repo: str):
    """Retain every occurrence and its provenance, excluding IP networks."""
    relative = path.relative_to(root).as_posix()
    rows, skipped = [], {"ip": 0, "unsupported": 0}
    comments = []
    previous_comment = False
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        value = line.strip()
        if not value:
            comments = []
            previous_comment = False
            continue
        if value.startswith("#") or value.startswith("//"):
            if not previous_comment:
                comments = []
            comments.append(value.lstrip("#/").strip())
            previous_comment = True
            continue
        previous_comment = False
        value, _, inline = value.partition("#")
        value = value.strip()
        try:
            ipaddress.ip_network(value, strict=False)
        except ValueError:
            pass
        else:
            skipped["ip"] += 1
            continue
        kind = "suffix"
        original = value
        if value.startswith(("full:", "domain:")):
            prefix, value = value.split(":", 1)
            kind = "exact" if prefix == "full" else "suffix"
        elif value.startswith(("regexp:", "keyword:", "include:")):
            skipped["unsupported"] += 1
            continue
        try:
            domain = normalize_domain(value, allow_leading_dot=kind == "suffix")
        except (ValueError, UnicodeError) as error:
            raise ValueError(f"{repo}/{relative}:{number}: {original!r}") from error
        rows.append({
            "domain": domain, "kind": kind, "repo": repo, "group": group,
            "path": relative, "line": number,
            "comment": " · ".join(filter(None, [*comments, inline.strip()])),
        })
    return rows, skipped


def parse_custom(path: Path):
    content = path.read_text(encoding="utf-8")
    data = json.loads(content)
    rows = []
    for rule in data.get("rules", []):
        for field, kind in (("domain_suffix", "suffix"), ("domain", "exact")):
            for value in rule.get(field, []):
                domain = normalize_domain(value, allow_leading_dot=kind == "suffix")
                # The generated JSON uses one quoted value per line.
                locations = [
                    n for n, line in enumerate(content.splitlines(), 1)
                    if line.strip().removesuffix(",") == json.dumps(value, ensure_ascii=False)
                ]
                rows.append({
                    "domain": domain, "kind": kind, "repo": OWN_REPO,
                    "group": "custom", "path": "custom-rules.json",
                    "line": locations[0] if len(locations) == 1 else None,
                    "comment": "",
                })
    if not rows:
        raise ValueError("Empty custom-rules.json")
    return rows


def build_index(own: Path, upstream: Path, own_sha: str, upstream_sha: str):
    rows, files = [], []
    skipped = {"ip": 0, "unsupported": 0}

    def add(path, root, group, repo):
        records, counts = parse_list(path, root, group, repo)
        rows.extend(records)
        files.append({"repo": repo, "path": path.relative_to(root).as_posix(),
                      "group": group, "entries": len(records), **counts})
        for key in skipped:
            skipped[key] += counts[key]

    cats = sorted((own / "cats").glob("*.lst"))
    if not cats:
        raise ValueError("No local categories found")
    for path in cats:
        add(path, own, "own", OWN_REPO)
    custom = parse_custom(own / "custom-rules.json")
    rows.extend(custom)
    files.append({"repo": OWN_REPO, "path": "custom-rules.json", "group": "custom",
                  "entries": len(custom), "ip": 0, "unsupported": 0})
    for folder in ("Categories", "Services", "src"):
        paths = sorted((upstream / folder).glob("*.lst"))
        if not paths:
            raise ValueError(f"No upstream files in {folder}")
        for path in paths:
            add(path, upstream, "sources" if folder == "src" else "upstream", UPSTREAM_REPO)
    for name, group in AGGREGATES.items():
        add(upstream / name, upstream, group, UPSTREAM_REPO)
        if not files[-1]["entries"]:
            raise ValueError(f"Empty upstream aggregate: {name}")
    rows.sort(key=lambda row: (row["group"], row["path"], row["line"] or 0, row["domain"]))
    return {
        "version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "revisions": {OWN_REPO: own_sha, UPSTREAM_REPO: upstream_sha},
        "files": files, "skipped": skipped, "entries": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--own", type=Path, default=ROOT)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    index = build_index(args.own, args.upstream, revision(args.own), revision(args.upstream))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n",
                           encoding="utf-8")
    print(f"Indexed {len(index['entries'])} occurrences from {len(index['files'])} files")
    print(f"Skipped: {index['skipped']}")


if __name__ == "__main__":
    main()
