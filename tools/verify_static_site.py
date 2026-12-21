#!/usr/bin/env python3
"""Static checks for the site without requiring a build step."""

from __future__ import annotations

import hashlib
import json
import re
import struct
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "site.config.json").read_text(encoding="utf-8"))


class ParsedHTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str]]] = []
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((tag.lower(), {k.lower(): v or "" for k, v in attrs}))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.text.append(data)


def fail(message: str) -> None:
    raise AssertionError(message)


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def parse_html(path: str) -> ParsedHTML:
    parser = ParsedHTML()
    parser.feed(read(path))
    return parser


def page_url(page: str) -> str:
    suffix = "/" if page == "index.html" else f"/{page}"
    return f"{CONFIG['domain']}{suffix}"


def normalize_local_url(value: str, source_page: str) -> str | None:
    if not value or value.startswith(("#", "mailto:", "tel:", "data:", "javascript:")):
        return None

    parsed = urlparse(value)
    if parsed.scheme in {"http", "https"}:
        if f"{parsed.scheme}://{parsed.netloc}" != CONFIG["domain"]:
            return None
        value = parsed.path or "/"
    elif parsed.netloc:
        return None

    value = value.split("#", 1)[0].split("?", 1)[0]
    if value in {"", "/"}:
        return "index.html"

    if value.startswith("/"):
        local = value.lstrip("/")
    else:
        local = str(Path(source_page).parent.joinpath(value))

    return str(Path(local))


def png_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        fail(f"{path} is not a PNG")
    return struct.unpack(">II", data[16:24])


def get_meta(parser: ParsedHTML, key: str, value: str) -> str | None:
    for tag, attrs in parser.tags:
        if tag == "meta" and attrs.get(key) == value:
            return attrs.get("content")
    return None


def get_link(parser: ParsedHTML, rel: str) -> str | None:
    for tag, attrs in parser.tags:
        if tag == "link" and rel in attrs.get("rel", "").split():
            return attrs.get("href")
    return None


def all_attr_values(parser: ParsedHTML, tag_names: Iterable[str], attr_names: Iterable[str]) -> list[str]:
    tags = set(tag_names)
    attrs = set(attr_names)
    values: list[str] = []
    for tag, tag_attrs in parser.tags:
        if tag in tags:
            values.extend(tag_attrs[attr] for attr in attrs if tag_attrs.get(attr))
    return values


REQUIRED_CONFIG_KEYS = {
    "siteName": str, "domain": str, "previewPort": int, "pages": list, "sitemapPaths": list,
    "requiredFiles": list, "pagesConfig": dict, "expectedExternalLinks": list,
    "allowedFormActions": list, "requiredMailtoLinks": list, "bannedPublicTerms": list,
    "disallowedScriptMarkers": list, "requiredPageText": dict, "socialCard": dict,
    "claimFamilies": dict, "claimScanExtraPaths": list, "claimScanCoverage": dict,
    "claimExemptions": list,
}
NON_EMPTY_KEYS = (
    "pages", "requiredFiles", "requiredMailtoLinks", "bannedPublicTerms",
    "disallowedScriptMarkers", "claimFamilies", "claimScanExtraPaths",
)


def check_config_schema() -> None:
    failures = []
    for key, kind in REQUIRED_CONFIG_KEYS.items():
        if key not in CONFIG:
            failures.append(f"site.config.json is missing {key}")
        elif not isinstance(CONFIG[key], kind) or isinstance(CONFIG[key], bool):
            failures.append(f"site.config.json {key} must be a {kind.__name__}")
    for key in NON_EMPTY_KEYS:
        if key in CONFIG and not CONFIG[key]:
            failures.append(f"site.config.json {key} must not be empty")
    pages_config = CONFIG.get("pagesConfig", {})
    for key in ("requiredIncludes", "requiredExcludes"):
        if not isinstance(pages_config.get(key), list) or not pages_config.get(key):
            failures.append(f"site.config.json pagesConfig.{key} must be a non-empty list")
    if failures:
        fail("; ".join(failures))


def yaml_publish_rules() -> tuple[list[str], list[str]]:
    includes: list[str] = []
    excludes: list[str] = []
    current: list[str] | None = None
    for line in read("_config.yml").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped == "include:":
            current = includes
        elif stripped == "exclude:":
            current = excludes
        elif stripped.startswith("- ") and current is not None and line.startswith(" "):
            current.append(stripped[2:].strip().strip('"').strip("'"))
        else:
            current = None
    return includes, excludes


def path_is_published(path: str, includes: list[str], excludes: list[str]) -> bool:
    parts = Path(path).parts
    included = any(path == item or path.startswith(f"{item}/") for item in includes)
    if any(part.startswith((".", "_")) for part in parts) and not included:
        return False
    if any(path == item or path.startswith(f"{item}/") for item in excludes):
        return False
    return True


def published_files() -> list[str]:
    includes, excludes = yaml_publish_rules()
    result = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True)
    return sorted(path for path in result.stdout.splitlines() if path_is_published(path, includes, excludes))


PROSE_SUFFIXES = (".html", ".htm", ".md", ".markdown", ".txt", ".svg", ".xml", ".json", ".css", ".js")
NOT_PROSE = {"robots.txt", "sitemap.xml", "assets/site.js"}


INTERNAL_PATHS = (
    "AGENTS.md", "CLAUDE.md", "README.md", "cloudflare-security.md", "site.config.json",
    "package.json", "package-lock.json", "playwright.config.js", "tools", "tests",
    "node_modules", "test-results", "playwright-report", ".github", ".cursor", ".site-root-marker",
)


def check_internal_files_unpublished() -> None:
    leaked = [
        path for path in published_files()
        if any(path == item or path.startswith(f"{item}/") for item in INTERNAL_PATHS)
    ]
    if leaked:
        fail(f"Internal files would be published by GitHub Pages: {leaked}")


def check_claim_scan_coverage() -> None:
    scanned = {*CONFIG["pages"], *CONFIG["claimScanExtraPaths"]}
    exempt = {item["path"]: item for item in CONFIG["claimScanCoverage"]["exempt"]}
    failures = []
    for path in published_files():
        if not path.endswith(PROSE_SUFFIXES) or path in scanned or path in NOT_PROSE:
            continue
        if path in exempt:
            if sha256(ROOT / path) != exempt[path]["sha256"]:
                failures.append(f"{path} changed since it was exempted from the claim scan; re-read it and re-pin its digest")
            continue
        failures.append(f"{path} is published but not scanned for public claims; add it to claimScanExtraPaths or pages")
    for path in scanned:
        if not (ROOT / path).is_file():
            failures.append(f"claim scan path is missing: {path}")
    if failures:
        fail("; ".join(failures))


def check_no_structured_data() -> None:
    failures = []
    for page in CONFIG["pages"]:
        scripts = [attrs for tag, attrs in parse_html(page).tags if tag == "script"]
        if any(attrs.get("type", "").casefold() == "application/ld+json" for attrs in scripts):
            failures.append(f"{page} must not contain structured data (application/ld+json)")
        if len(scripts) != 1 or scripts[0].get("src") != "assets/site.js" or "defer" not in scripts[0]:
            failures.append(f"{page} must load only the deferred assets/site.js script")
    if failures:
        fail("; ".join(failures))


def check_required_files() -> None:
    for path in CONFIG["requiredFiles"]:
        if not (ROOT / path).exists():
            fail(f"Required file missing: {path}")


def check_pages_publish_config() -> None:
    if (ROOT / ".nojekyll").exists():
        fail(".nojekyll disables _config.yml excludes; remove it before publishing from the repository root")

    includes, excludes = yaml_publish_rules()
    pages_config = CONFIG["pagesConfig"]
    for item in pages_config["requiredIncludes"]:
        if item not in includes:
            fail(f"_config.yml include: must list {item}")
    for item in pages_config["requiredExcludes"]:
        if item not in excludes:
            fail(f"_config.yml exclude: must list {item}")
        if item in includes:
            fail(f"_config.yml must not include {item}")


def check_html_pages() -> None:
    external_seen: set[str] = set()

    for page in CONFIG["pages"]:
        parser = parse_html(page)
        expected = page_url(page)

        title_seen = any(tag == "title" for tag, _ in parser.tags)
        if not title_seen:
            fail(f"{page} is missing <title>")

        if get_link(parser, "canonical") != expected:
            fail(f"{page} canonical URL must be {expected}")
        if get_meta(parser, "property", "og:url") != expected:
            fail(f"{page} og:url must be {expected}")
        if not get_meta(parser, "name", "description"):
            fail(f"{page} is missing meta description")
        if not get_meta(parser, "property", "og:image"):
            fail(f"{page} is missing og:image")
        if not get_meta(parser, "name", "twitter:image"):
            fail(f"{page} is missing twitter:image")

        for tag, attrs in parser.tags:
            if tag == "img" and "alt" not in attrs:
                fail(f"{page} has image without alt text: {attrs.get('src', '<missing src>')}")

        for value in all_attr_values(parser, {"a", "link", "script", "img", "source", "form"}, {"href", "src", "action"}):
            parsed = urlparse(value)
            if parsed.scheme in {"http", "https"} and f"{parsed.scheme}://{parsed.netloc}" != CONFIG["domain"]:
                external_seen.add(value)

            local = normalize_local_url(value, page)
            if local and not (ROOT / local).exists():
                fail(f"{page} references missing local asset/page: {value} -> {local}")

        page_text = " ".join(parser.text).casefold()
        for required in CONFIG["requiredPageText"].get(page, []):
            if required.casefold() not in page_text:
                fail(f"{page} is missing required text: {required}")

    for expected in CONFIG["expectedExternalLinks"]:
        if expected not in external_seen:
            fail(f"Expected external link/form action not found: {expected}")


def check_forms() -> None:
    allowed = set(CONFIG["allowedFormActions"])
    for page in CONFIG["pages"]:
        parser = parse_html(page)
        for tag, attrs in parser.tags:
            if tag == "form" and attrs.get("action") not in allowed:
                fail(f"{page} has unexpected form action: {attrs.get('action')}")


def check_mailto_placeholders() -> None:
    expected = set(CONFIG["requiredMailtoLinks"])
    found: set[str] = set()
    for page in CONFIG["pages"]:
        parser = parse_html(page)
        for tag, attrs in parser.tags:
            if tag in {"span", "a"} and attrs.get("data-email-user") and attrs.get("data-email-domain"):
                found.add(f"{attrs['data-email-user']}@{attrs['data-email-domain']}")
            if tag == "a" and attrs.get("href", "").startswith("mailto:"):
                found.add(attrs["href"].removeprefix("mailto:"))
    missing = expected - found
    if missing:
        fail(f"Missing expected mailto/data-email links: {sorted(missing)}")


def check_sitemap_and_robots() -> None:
    robots = read("robots.txt")
    expected_sitemap = f"Sitemap: {CONFIG['domain']}/sitemap.xml"
    if expected_sitemap not in robots:
        fail(f"robots.txt must contain {expected_sitemap}")

    tree = ET.parse(ROOT / "sitemap.xml")
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [node.text for node in tree.findall(".//sm:loc", ns)]
    expected = [f"{CONFIG['domain']}{path}" for path in CONFIG["sitemapPaths"]]
    if locs != expected:
        fail(f"sitemap.xml locs differ. Expected {expected}, got {locs}")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def svg_text_lines(source: str) -> list[str]:
    root = ET.fromstring(source)
    lines = []
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] == "text":
            text = " ".join("".join(element.itertext()).split())
            if text:
                lines.append(text)
    return lines


def check_social_card() -> None:
    image = ROOT / "social-card.png"
    if png_dimensions(image) != (1200, 630):
        fail("social-card.png must be 1200x630")
    card = CONFIG["socialCard"]
    failures: list[str] = []
    svg = read("social-card.svg")
    svg_root = ET.fromstring(svg)
    if svg_root.attrib.get("width") != str(card["width"]) or svg_root.attrib.get("height") != str(card["height"]):
        failures.append("social-card.svg dimensions differ from socialCard config")
    if svg_text_lines(svg) != card["expectedSvgText"]:
        failures.append(f"social-card.svg text differs from socialCard.expectedSvgText: {svg_text_lines(svg)}")
    if sha256(image) != card["pngSha256"]:
        failures.append("social-card.png digest differs; re-render with npm run card and re-pin in the same commit, never edit the digest alone")
    for path, expected in card["inputSha256"].items():
        if sha256(ROOT / path) != expected:
            failures.append(f"social-card input changed: {path}; re-render with npm run card and re-pin every digest in the same commit")
    for page in CONFIG["pages"]:
        parser = parse_html(page)
        for attr, key in (("property", "og:image"), ("name", "twitter:image")):
            value = urlparse(get_meta(parser, attr, key) or "")
            if value.path != "/social-card.png" or value.query != f"v={card['version']}":
                failures.append(f"{page} {key} must point to /social-card.png?v={card['version']}")
    command = ["node", "-e", "process.stdout.write(require('@playwright/test').chromium.executablePath())"]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        failures.append("cannot read the Playwright Chromium path; install dev dependencies before verifying")
    else:
        match = re.search(r"chromium-(\d+)", result.stdout)
        revision = match.group(1) if match else None
        if revision != card["chromiumRevision"]:
            failures.append(f"Chromium revision {revision!r} differs from pin {card['chromiumRevision']!r}; re-render and re-pin in the same commit")
    if failures:
        fail("; ".join(failures))


def check_security_txt() -> None:
    text = read(".well-known/security.txt")
    required = [
        "Contact: mailto:hello@twodesks.app",
        f"Canonical: {CONFIG['domain']}/.well-known/security.txt",
        "Expires:"
    ]
    for item in required:
        if item not in text:
            fail(f"security.txt missing {item}")


def check_banned_public_terms() -> None:
    public_files = sorted({*CONFIG["pages"], *CONFIG["claimScanExtraPaths"], "robots.txt", "sitemap.xml"})
    terms = [term.casefold() for term in CONFIG["bannedPublicTerms"]]
    for path in public_files:
        haystack = read(path).casefold()
        for term in terms:
            if term in haystack:
                fail(f"{path} contains banned public term: {term}")


BLOCK_TAGS = frozenset({
    "p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "summary", "td", "th", "dt", "dd",
    "figcaption", "blockquote", "title", "button", "label", "div", "section", "header",
    "footer", "nav", "main", "ul", "ol", "details", "table", "tr", "body", "head",
})
A11Y_ATTRS = ("alt", "aria-label", "aria-description", "title", "placeholder", "data-email-text", "data-email-label")


class ClaimText(HTMLParser):
    """Splits a page into the text units a reader sees, including metadata and labels."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.units: list[str] = []
        self.buffer: list[str] = []
        self.skip = 0

    def flush(self) -> None:
        text = " ".join("".join(self.buffer).split())
        if text:
            self.units.append(text)
        self.buffer = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {k.lower(): v or "" for k, v in attrs}
        if tag in ("script", "style"):
            self.skip += 1
        if tag in BLOCK_TAGS:
            self.flush()
        if tag == "meta" and values.get("content") and (values.get("name") or values.get("property")):
            self.units.append(" ".join(values["content"].split()))
        for attr in A11Y_ATTRS:
            if values.get(attr, "").strip():
                self.units.append(" ".join(values[attr].split()))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag in BLOCK_TAGS:
            self.flush()

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.buffer.append(data)

    def handle_comment(self, data: str) -> None:
        text = " ".join(data.split())
        if text:
            self.units.append(text)


def claim_units(path: str, source: str | None = None) -> list[str]:
    source = read(path) if source is None else source
    if path.endswith(".html"):
        parser = ClaimText()
        parser.feed(source)
        parser.close()
        parser.flush()
        return parser.units
    if path.endswith(".svg"):
        return svg_text_lines(source)
    if path.endswith(".css"):
        return [" ".join(text.split()) for _, text in re.findall(r"content\s*:\s*([\"'])(.*?)\1", source, re.S) if text.strip()]
    return [" ".join(block.split()) for block in re.split(r"\n\s*\n", source) if block.strip()]


NEGATION = re.compile(r"\b(?:not|no|never|nor|without|cannot)\b|n't\b", re.IGNORECASE)
CLAUSE_BREAK = re.compile(r"[.;:!?]|\bbut\b", re.IGNORECASE)


def is_negated(text: str, start: int) -> bool:
    """True when a negation word comes earlier in the same sentence, so honest disclaimers pass."""
    before = text[:start]
    clause = CLAUSE_BREAK.split(before)[-1]
    return bool(NEGATION.search(clause))


def claim_hits(text: str) -> list[tuple[str, str]]:
    hits = []
    for family, patterns in sorted(CONFIG["claimFamilies"].items()):
        for pattern in patterns:
            match = next((m for m in re.finditer(pattern, text, re.IGNORECASE) if not is_negated(text, m.start())), None)
            if match:
                hits.append((family, match.group(0)))
                break
    return hits


def claim_violations(path: str, units: list[str]) -> list[tuple[str, str, str]]:
    return [(family, match, unit) for unit in units for family, match in claim_hits(unit)]


def check_prohibited_claims() -> None:
    paths = [*CONFIG["pages"], *CONFIG["claimScanExtraPaths"]]
    exemptions = CONFIG["claimExemptions"]
    usage = [0 for _ in exemptions]
    failures = []
    for path in paths:
        for family, match, unit in claim_violations(path, claim_units(path)):
            hits = [
                index for index, exemption in enumerate(exemptions)
                if exemption["path"] == path and exemption["family"] == family
                and " ".join(exemption["unit_text"].split()) == unit
            ]
            if hits:
                for index in hits:
                    usage[index] += 1
                continue
            failures.append(f"family {family}: {path} {match!r} in {unit!r}")
    for index, exemption in enumerate(exemptions):
        if usage[index] != exemption["expected_count"]:
            failures.append(f"claim exemption {index + 1} expected {exemption['expected_count']} matches, saw {usage[index]}")
    if failures:
        fail("Prohibited public claims: " + " | ".join(failures))


CLAIM_SELFTEST = {
    "P": (["Coincierge is free forever.", "Free, forever.", "No subscription, ever", "Never pay for Coincierge", "Lifetime free", "It will always be free"],
          ["Coincierge is planned to be free", "Export is free."]),
    "D": (["You will never lose a record.", "Your data is never lost", "Bank-level security", "Encrypted end-to-end", "End-to-end encryption",
           "Zero-knowledge encryption", "Fully secure", "Your records are completely safe", "Your records are always safe",
           "Automatic iCloud backup", "Backed up automatically to iCloud", "Automatic backups"],
          ["Deleted entries can be restored for 30 days.", "There is then no automatic backup.", "It is not end-to-end encrypted."]),
    "B": (["Coincierge connects to your bank.", "Link your bank account", "Connect your bank", "Bank sync", "Imports transactions from your bank",
           "Connects with over 2,000 banks", "Automatic import of transactions"],
          ["Coincierge does not connect to banks.", "No. It doesn't connect to your bank.", "No bank feeds.", "We don't use Plaid.",
           "Coincierge is entered by hand and does not connect to banks."]),
    "A": (["Coincierge helps you save more.", "Save more every month", "Spend smarter", "Tells you how much you can spend", "Grow your net worth",
           "Get out of debt faster", "Investment advice", "Your personal financial advisor", "It recommends how much to spend."],
          ["It does not recommend what to spend, save or invest.", "It does not provide financial, tax or investment advice.",
           "Coincierge is not a financial adviser.", "It is a record-keeping tool and does not provide financial, tax or investment advice."]),
    "S": (["The #1 budgeting app", "The best household finance app", "AI insights", "Powered by AI", "Award-winning design"],
          ["A calm, private app for iPhone", "Your household's money, in one place."]),
    "R": (["Available now on the App Store", "Download on the App Store", "Get it on the App Store", "Out now", "Coming soon to the App Store",
           "Launching in March 2027"],
          ["It is not on the App Store yet.", "Coincierge is not available on the App Store yet.", "We have not set a release date."]),
}
EXTRACTOR_SELFTEST = [
    ('<p>Coincierge <strong>connects</strong> to <em>your bank</em>.</p>', "B"),
    ('<div aria-description="Bank-level security"></div>', "D"),
    ('<!-- Free forever -->', "P"),
    ('<meta name="description" content="The best budgeting app">', "S"),
    ('<img alt="Download on the App Store" src="x.png">', "R"),
]


def check_claim_selftest() -> None:
    failures = []
    for family, (must_match, must_pass) in CLAIM_SELFTEST.items():
        patterns = CONFIG["claimFamilies"][family]
        for text in must_match:
            if family not in [found for found, _ in claim_hits(text)]:
                failures.append(f"family {family} missed {text!r}")
        for text in must_pass:
            hits = claim_hits(text)
            if hits:
                failures.append(f"{hits} wrongly flagged {text!r}")
    for markup, family in EXTRACTOR_SELFTEST:
        units = claim_units("fixture.html", markup)
        if not any(found == family for found, _, _ in claim_violations("fixture.html", units)):
            failures.append(f"extractor missed family {family} in {markup!r}")
    css_units = claim_units("fixture.css", 'p::after { content: "Bank-level security"; }')
    if not any(found == "D" for found, _, _ in claim_violations("fixture.css", css_units)):
        failures.append("extractor missed a claim in a CSS content string")
    if set(CLAIM_SELFTEST) != set(CONFIG["claimFamilies"]):
        failures.append("every claim family needs self-test cases")
    if failures:
        fail("Claim rule self-test failed: " + "; ".join(failures))


def check_disallowed_script_markers() -> None:
    paths = [*CONFIG["pages"], "assets/site.js"]
    markers = [marker.casefold() for marker in CONFIG["disallowedScriptMarkers"]]
    for path in paths:
        haystack = read(path).casefold()
        for marker in markers:
            if marker in haystack:
                fail(f"{path} contains disallowed script marker: {marker}")


def main() -> int:
    check_config_schema()
    checks = [
        check_required_files,
        check_pages_publish_config,
        check_html_pages,
        check_forms,
        check_mailto_placeholders,
        check_sitemap_and_robots,
        check_social_card,
        check_security_txt,
        check_banned_public_terms,
        check_claim_selftest,
        check_internal_files_unpublished,
        check_claim_scan_coverage,
        check_prohibited_claims,
        check_no_structured_data,
        check_disallowed_script_markers
    ]

    for check in checks:
        check()

    print(f"Static verification passed for {CONFIG['siteName']}.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as error:
        print(f"Static verification failed: {error}", file=sys.stderr)
        raise SystemExit(1)
