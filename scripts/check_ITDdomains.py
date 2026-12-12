#!/usr/bin/env python3
"""Compare custom domain suffixes with the selected upstream lists."""
import ipaddress
import json
import re
import urllib.request
from pathlib import Path

SOURCES = [
    "https://raw.githubusercontent.com/itdoginfo/allow-domains/refs/heads/main/Russia/inside-raw.lst",
    "https://raw.githubusercontent.com/itdoginfo/allow-domains/refs/heads/main/Categories/hodca.lst",
]
ROOT = Path(__file__).resolve().parent.parent
CUSTOM_RULES_FILE = ROOT / "custom-rules.json"
OUTPUT_FILE = ROOT / "delta.lst"
DUPLICATES_FILE = ROOT / "duplicates.lst"
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")


def normalize_domain(value: str, *, allow_leading_dot: bool = False) -> str:
    """Canonicalize a domain or suffix; preserve an explicit leading dot."""
    value = value.strip().removesuffix(".")
    leading_dot = value.startswith(".")
    if leading_dot:
        if not allow_leading_dot:
            raise ValueError(f"Leading dot is not allowed: {value!r}")
        value = value[1:]
    value = value.encode("idna").decode("ascii").lower()
    try:
        ipaddress.ip_address(value)
    except ValueError:
        pass
    else:
        raise ValueError(f"IP address is not a domain: {value!r}")
    if not value or len(value) > 253 or not all(
        LABEL.fullmatch(label) for label in value.split(".")
    ):
        raise ValueError(f"Invalid domain: {value!r}")
    return ("." if leading_dot else "") + value


def match_kind(domain: str, suffix: str) -> str | None:
    """Classify normalized suffix rules relative to a normalized plain domain.

    exact/parent: the upstream rule covers the entire custom suffix.
    child: only a subset is covered, including .example.com vs example.com.
    """
    if domain == suffix:
        return "exact"
    bare = suffix.removeprefix(".")
    if domain.endswith("." + bare):
        return "parent"
    if bare.endswith("." + domain) or (suffix.startswith(".") and bare == domain):
        return "child"
    return None


def parse_source(text: str, source: str) -> set[str]:
    """Read plain suffix lists; refuse unknown syntax rather than lose coverage."""
    domains = set()
    for number, line in enumerate(text.splitlines(), 1):
        value = line.split("#", 1)[0].strip()
        if not value:
            continue
        try:
            domains.add(normalize_domain(value, allow_leading_dot=True))
        except (ValueError, UnicodeError) as error:
            raise ValueError(f"{source}:{number}: {value!r}: {error}") from error
    if not domains:
        raise ValueError(f"Empty upstream list: {source}")
    return domains


def fetch_domains(url: str) -> set[str]:
    with urllib.request.urlopen(url, timeout=30) as response:
        return parse_source(response.read().decode("utf-8-sig"), url)


def load_custom_domains(filepath: Path) -> list[str]:
    with filepath.open(encoding="utf-8") as handle:
        data = json.load(handle)
    domains = {
        normalize_domain(value)
        for rule in data.get("rules", [])
        for value in rule.get("domain_suffix", [])
    }
    if not domains:
        raise ValueError("Empty custom domain list")
    return sorted(domains)


def compare(custom_domains: list[str], sources: dict[str, set[str]]):
    """Return delta, duplicates and per-domain matches with source provenance."""
    delta, duplicates, matches = [], [], {}
    for domain in sorted(set(custom_domains)):
        hits = []
        for source, suffixes in sorted(sources.items()):
            for suffix in sorted(suffixes):
                kind = match_kind(domain, suffix)
                if kind:
                    hits.append((source, suffix, kind))
        if hits:
            matches[domain] = hits
        if any(kind in ("exact", "parent") for _, _, kind in hits):
            duplicates.append(domain)
        else:
            delta.append(domain)
    return delta, duplicates, matches


def write_list(path: Path, values: list[str]):
    content = "".join(value + "\n" for value in values)
    if not path.exists() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8")


def main():
    # Finish all downloads and validation before writing either output.
    sources = {}
    for url in SOURCES:
        print(f"Fetching {url}")
        sources[url] = fetch_domains(url)
        print(f"  {len(sources[url])} unique suffixes")
    custom = load_custom_domains(CUSTOM_RULES_FILE)
    delta, duplicates, matches = compare(custom, sources)
    for domain, hits in matches.items():
        for source, suffix, kind in hits:
            print(f"[{kind.upper()}] {domain} -> {suffix} ({source})")
    write_list(OUTPUT_FILE, delta)
    write_list(DUPLICATES_FILE, duplicates)
    print(f"Custom: {len(custom)}; delta: {len(delta)}; duplicates: {len(duplicates)}")


if __name__ == "__main__":
    main()
