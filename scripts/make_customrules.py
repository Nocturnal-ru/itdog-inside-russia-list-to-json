#!/usr/bin/env python3
"""Build a domain-only sing-box rule-set from cats/*.lst."""
import argparse
import ipaddress
import json
from pathlib import Path
import re
import tempfile

ROOT = Path(__file__).resolve().parent.parent
EXCLUDED_FILES = {"steam.lst", "youtube_narrow.lst", "mygeoipblock.lst", "metamy.lst"}
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")


def build(cats_dir: Path) -> dict:
    domains = set()
    for path in sorted(cats_dir.glob("*.lst")):
        if path.name in EXCLUDED_FILES:
            print(f"[EXCLUDE] {path.name}")
            continue
        for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            value = raw.strip()
            if not value or value.startswith("#"):
                continue
            try:
                ipaddress.ip_network(value, strict=False)
            except ValueError:
                pass
            else:
                print(f"[SKIP IP] {path.name}:{number}: {value}")
                continue
            try:
                domain = value.removesuffix(".").encode("idna").decode("ascii").lower()
                if (len(domain) > 253 or "." not in domain or
                        not all(LABEL.fullmatch(label) for label in domain.split("."))):
                    raise ValueError("invalid domain suffix")
            except (UnicodeError, ValueError) as error:
                raise ValueError(f"{path}:{number}: {value!r}: {error}") from error
            if domain in domains:
                print(f"[DUPLICATE] {path.name}:{number}: {domain}")
            domains.add(domain)
    if not domains:
        raise ValueError("Refusing to generate an empty custom rule-set")
    return {"version": 3, "rules": [{"domain_suffix": sorted(domains)}]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if output is not current")
    args = parser.parse_args()
    output = ROOT / "custom-rules.json"
    data = build(ROOT / "cats")
    content = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    print(f"[OK] {len(data['rules'][0]['domain_suffix'])} unique domains")
    if args.check:
        if not output.exists() or output.read_text(encoding="utf-8") != content:
            raise SystemExit("custom-rules.json is out of date")
        return
    if output.exists() and output.read_text(encoding="utf-8") == content:
        return
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=ROOT, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(content)
    try:
        temporary.chmod(0o644)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
