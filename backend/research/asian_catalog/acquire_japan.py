"""Offline MAFF English recipe discovery and bounded, cached HTML acquisition.

This module is never imported by the customer API. Discovery and extraction do
not accept recipes, invent quantities, translate methods, or fetch photographs.
The raw HTML and a byte manifest stay in the caller's external research folder.
"""

import argparse
import hashlib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

from lxml import html

BASE = "https://www.maff.go.jp/e/policies/market/k_ryouri/"
TERMS = "https://www.maff.go.jp/e/use/term_use.html"
MAX_BYTES = 3_000_000


def clean(value: str) -> str:
    return " ".join(value.split())


def text(node) -> str:
    return clean(" ".join(node.itertext()))


def reference_key(url: str) -> str:
    # Editions may change .jpg to .jpeg and zero-pad the source's dish ID.
    stem = Path(urlparse(url).path).stem
    stem = re.sub(r"-\d+$", "", stem)
    return "_".join(str(int(part)) if part.isdigit() else part for part in stem.split("_"))


def by_class(node, name: str):
    return node.xpath(
        './/*[contains(concat(" ", normalize-space(@class), " "), $name)]',
        name=f" {name} ",
    )


def dump(path: Path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


class Cache:
    def __init__(self, root: Path, offline: bool):
        self.root = root
        self.offline = offline
        self.root.mkdir(parents=True, exist_ok=True)
        manifest_path = root / "manifest.json"
        self.manifest = (
            json.loads(manifest_path.read_text("utf-8")) if manifest_path.exists() else {}
        )

    def fetch(self, url: str) -> bytes:
        if urlparse(url).netloc not in {"www.maff.go.jp", "www.digital.go.jp"}:
            raise ValueError(f"Unreviewed source host: {url}")
        key = hashlib.sha256(url.encode()).hexdigest()
        path = self.root / f"{key}.html"
        if path.exists():
            raw = path.read_bytes()
            expected = self.manifest[url]["sha256"]
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError(f"Changed cached bytes: {path}")
            return raw
        if self.offline:
            raise FileNotFoundError(f"Not cached: {url}")
        time.sleep(0.2)
        request = Request(url, headers={"User-Agent": "CraveWise-offline-culinary-research/1.0"})
        with urlopen(request, timeout=40) as response:
            if "text/html" not in response.headers.get("Content-Type", ""):
                raise ValueError("Only source HTML is acquired; images are excluded")
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("Source exceeds document byte limit")
            record = {
                "url": url,
                "final_url": response.url,
                "fetched_at": datetime.now(UTC).isoformat(),
                "last_modified": response.headers.get("Last-Modified"),
                "etag": response.headers.get("ETag"),
                "content_type": response.headers.get("Content-Type"),
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "file": path.name,
            }
        path.write_bytes(raw)
        self.manifest[url] = record
        dump(self.root / "manifest.json", self.manifest)
        return raw


def discover(cache: Cache) -> list[dict]:
    homepage = html.fromstring(cache.fetch(urljoin(BASE, "index.html")))
    prefectures = {}
    for anchor in homepage.xpath('//a[contains(@href,"search_menu/pref/")]'):
        url = urljoin(BASE, anchor.get("href"))
        prefectures[url] = text(anchor)
    if len(prefectures) != 47:
        raise ValueError(f"Expected 47 prefectural indexes; found {len(prefectures)}")
    found = {}
    for url, prefecture in prefectures.items():
        document = html.fromstring(cache.fetch(url))
        japanese_indexes = document.xpath(
            '//a[contains(@href,"/j/keikaku/syokubunka/k_ryouri/search_menu/area/")]/@href'
        )
        linked_index = japanese_indexes[0] if len(set(japanese_indexes)) == 1 else None
        expected_slug = "yamanasi" if prefecture == "Yamanashi" else prefecture.lower()
        linked_prefecture_matches = (
            linked_index is not None and Path(urlparse(linked_index).path).stem == expected_slug
        )
        japanese_index = (
            linked_index
            if linked_prefecture_matches
            else (
                "https://www.maff.go.jp/j/keikaku/syokubunka/k_ryouri/search_menu/area/"
                f"{expected_slug}.html"
            )
        )
        for anchor in document.xpath("//a[@href]"):
            recipe_url = urljoin(url, anchor.get("href"))
            match = re.search(r"/search_menu/(\d+)/index\.html$", recipe_url)
            if not match:
                continue
            headings = anchor.xpath(".//h2|.//h3|.//h4|.//h5")
            name = (
                text(headings[0])
                if headings
                else next(
                    (clean(line) for line in anchor.text_content().splitlines() if clean(line)), ""
                )
            )
            found[recipe_url] = {
                "external_id": f"maff-en-{match[1]}",
                "name": name,
                "prefecture": prefecture,
                "source_url": recipe_url,
                "listing_text": text(anchor),
                "index_reference_filename": Path(
                    urlparse(anchor.xpath(".//img/@src")[0]).path
                ).name,
                "japanese_index_url": japanese_index,
                "english_index_japanese_navigation_url": linked_index,
                "japanese_index_linked_from_english": linked_prefecture_matches,
            }
    return list(found.values())


def extract(raw: bytes, listing: dict, record: dict) -> dict:
    document = html.fromstring(raw)
    headings = document.xpath('//h2/span[contains(@class,"name")]')
    ingredients = []
    for container in by_class(document, "material-list"):
        for row in container.xpath("./ul/li"):
            names, amounts = by_class(row, "name"), by_class(row, "quantity")
            ingredients.append(
                {
                    "original": text(row),
                    "name": text(names[0]) if names else "",
                    "amount": text(amounts[0]) if amounts else "",
                }
            )
    steps = []
    for container in by_class(document, "howto-list"):
        for row in container.xpath("./ul/li|./ol/li"):
            paragraphs = row.xpath("./p")
            grouped = "\n".join(text(p) for p in paragraphs)
            # Some publishers place a warning or nested list beside paragraphs.
            # Preserve all action text even if it cannot be segmented reliably.
            steps.append(grouped if clean(grouped) == text(row) else text(row))
    notes = [text(p) for n in by_class(document, "recipe-notes") for p in n.xpath("./p")]
    provider = [n for n in notes if re.match(r"provider\s*:", n, re.I)]
    servings = document.xpath('//h4[contains(.,"Ingredients")]')
    descriptions = []
    for node in document.xpath("//h3|//h4"):
        label = text(node)
        if label in {"Ingredients", "How to cook", "RECIPE"} or label.startswith("Ingredients"):
            continue
        parent = node.getparent()
        paragraphs = [text(p) for p in parent.xpath("./p")]
        if paragraphs:
            descriptions.append({"heading": label, "paragraphs": paragraphs})
    issues = []
    if not ingredients:
        issues.append("No source ingredient rows")
    if not steps:
        issues.append("No source method steps")
    if not headings:
        issues.append("No recipe title heading")
    if any(not row["amount"] for row in ingredients):
        issues.append("One or more quantities absent from source")
    return {
        **listing,
        "source": "maff",
        "name": text(headings[0]) if headings else listing["name"],
        "language": "en",
        "translation_policy": "Publisher English edition retained; no machine translation applied",
        "raw_sha256": record["sha256"],
        "revision_id": record["last_modified"] or record["fetched_at"],
        "fetched_at": record["fetched_at"],
        "raw_file": record["file"],
        "ingredients": ingredients,
        "steps": steps,
        "notes": notes,
        "serving_group": [text(n) for n in servings],
        "description": descriptions,
        "author": "; ".join(provider)
        if provider
        else "MAFF Our Regional Cuisines; regional selection committees",
        "provider_statements": provider,
        "authorship_scope": (
            "Page provider and institutional curation; chef credentials not inferred"
        ),
        "license": {
            "name": (
                "MAFF published Public Data License (Version 1.0), subject to stated exceptions"
            ),
            "url": TERMS,
            "attribution": (
                "Source: Ministry of Agriculture, Forestry and Fisheries website "
                f"({listing['source_url']})"
            ),
            "images_copied": False,
            "changes": (
                "Extracted source text and source action grouping retained; "
                "normalized data fields added. No government endorsement implied."
            ),
        },
        "extraction_issues": issues,
        "review_status": "unreviewed",
    }


def japanese_originals(cache: Cache, candidates: list[dict]):
    """Cross-link bilingual indexes, retaining original Japanese source text.

    Image reference filenames are compared as index identifiers only. No image
    bytes are requested. A non-unique correspondence is left unresolved.
    """
    lookup = {}
    for candidate in candidates:
        index_url = candidate["japanese_index_url"]
        if index_url not in lookup:
            document = html.fromstring(cache.fetch(index_url))
            links = {}
            for anchor in document.xpath('//a[contains(@href,"../menu/")]'):
                filenames = anchor.xpath(".//img/@src")
                if filenames:
                    key = reference_key(filenames[0])
                    links.setdefault(key, []).append(urljoin(index_url, anchor.get("href")))
            lookup[index_url] = links
        matches = lookup[index_url].get(reference_key(candidate["index_reference_filename"]), [])
        if len(matches) != 1:
            candidate["extraction_issues"].append("Original Japanese index match unresolved")
            continue
        url = matches[0]
        document = html.fromstring(cache.fetch(url))
        ingredients = []
        for container in by_class(document, "menu_material"):
            for row in container.xpath("./li/ul"):
                values = row.xpath("./li")
                ingredients.append(
                    {
                        "name": text(values[0]) if values else "",
                        "amount": text(values[1]) if len(values) > 1 else "",
                        "original": text(row),
                    }
                )
        steps = []
        for container in by_class(document, "recipe"):
            for row in container.xpath("./li"):
                values = by_class(row, "txt")
                steps.append(text(values[0]) if values else text(row))
        providers = [text(n) for n in document.xpath('//p[contains(.,"レシピ提供元名")]')]
        record = cache.manifest[url]
        candidate["japanese_original"] = {
            "source_url": url,
            "raw_file": record["file"],
            "raw_sha256": record["sha256"],
            "revision_id": record["last_modified"] or record["fetched_at"],
            "language": "ja",
            "ingredients": ingredients,
            "steps": steps,
            "provider_statements": providers,
            "index_match_rule": (
                "Unique reference stem within same prefectural index; "
                "image extension, edition copy suffix and numeric zero padding normalized"
            ),
        }
        if ingredients and len(ingredients) != len(candidate["ingredients"]):
            candidate["extraction_issues"].append("English/Japanese ingredient row count differs")
        if steps and len(steps) != len(candidate["steps"]):
            candidate["extraction_issues"].append("English/Japanese method step count differs")
        dump(cache.root / "candidates.json", candidates)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument(
        "--selected", type=Path, help="JSON list of discovered recipe IDs to acquire"
    )
    parser.add_argument("--japanese-originals", action="store_true")
    args = parser.parse_args()
    cache = Cache(args.root, args.offline)
    for url in (TERMS, urljoin(BASE, "about/index.html")):
        cache.fetch(url)
    discovered = discover(cache)
    dump(args.root / "discovered.json", discovered)
    if args.selected:
        selected = json.loads(args.selected.read_text("utf-8"))
        ids = {row["external_id"]: row for row in discovered}
        candidates = []
        for external_id in selected:
            listing = ids[external_id]
            raw = cache.fetch(listing["source_url"])
            candidates.append(extract(raw, listing, cache.manifest[listing["source_url"]]))
            dump(args.root / "candidates.json", candidates)
        if args.japanese_originals:
            japanese_originals(cache, candidates)
        print(
            json.dumps(
                {
                    "discovered": len(discovered),
                    "acquired": len(candidates),
                    "extraction_issues": sum(bool(c["extraction_issues"]) for c in candidates),
                }
            )
        )
    else:
        print(json.dumps({"discovered": len(discovered), "cached_html": len(cache.manifest)}))


if __name__ == "__main__":
    main()
