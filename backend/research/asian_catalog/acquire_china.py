"""Acquire pinned HowToCook recipe Markdown for offline candidate review.

No photographs, archives, runtime integration, automatic translation, ingredient
identity guesses, or acceptance decisions. The source is a community cookbook;
its published Unlicense is recorded without asserting professional credentials.
"""

import argparse
import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

REPOSITORY = "Anduin2017/HowToCook"
REVISION = "3dfa950f6daf0a5b311fc46619f1b559bac980c4"
ROOT_URL = f"https://github.com/{REPOSITORY}"
RAW_URL = f"https://raw.githubusercontent.com/{REPOSITORY}/{REVISION}/"
API_URL = f"https://api.github.com/repos/{REPOSITORY}/"


def dump(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def source_target(output: Path, source_path: str) -> Path:
    """Keep pinned Git paths, including native names, within the explicit cache."""
    if (
        not source_path
        or "\\" in source_path
        or ":" in source_path
        or any(part in {"", ".", ".."} for part in source_path.split("/"))
    ):
        raise ValueError("Invalid source path")
    root = output.resolve()
    target = (root / "originals" / PurePosixPath(source_path)).resolve()
    if not target.is_relative_to(root):
        raise ValueError("Invalid source path outside acquisition cache")
    return target


def download(url: str) -> bytes:
    if urlparse(url).netloc not in {"api.github.com", "raw.githubusercontent.com"}:
        raise ValueError(f"Unreviewed acquisition host: {url}")
    request = Request(url, headers={"User-Agent": "CraveWise-offline-culinary-research/1.0"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=40) as response:
                raw = response.read(2_000_001)
                if len(raw) > 2_000_000:
                    raise ValueError("Source exceeded the small-document acquisition limit")
                return raw
        except OSError:
            if attempt == 2:
                raise
            time.sleep(attempt + 1)
    raise RuntimeError("Download failed")


def section_blocks(raw: str) -> list[dict]:
    headings = list(re.finditer(r"(?m)^##\s+(.+?)\s*$", raw))
    return [
        {
            "heading": heading[1],
            "markdown": raw[
                heading.end() : headings[i + 1].start() if i + 1 < len(headings) else len(raw)
            ].strip(),
        }
        for i, heading in enumerate(headings)
    ]


def action_blocks(markdown: str) -> list[str]:
    """Preserve top-level action order and original nested bullets/paragraphs."""
    lines = markdown.splitlines()
    blocks = []
    current = []
    for line in lines:
        if re.match(r"^(?:\d+[.)]|[-*+])\s+", line) and current:
            blocks.append("\n".join(current).strip())
            current = []
        current.append(line)
    if current:
        blocks.append("\n".join(current).strip())
    return [block for block in blocks if block]


def method_groups(markdown: str) -> list[dict]:
    parts = re.split(r"(?m)^###\s+(.+?)\s*$", markdown)
    groups = [{"heading": None, "markdown": parts[0].strip()}] if parts[0].strip() else []
    groups.extend(
        {"heading": parts[i].strip(), "markdown": parts[i + 1].strip()}
        for i in range(1, len(parts), 2)
    )
    return [{**group, "actions": action_blocks(group["markdown"])} for group in groups]


def extract(raw: bytes, path: str) -> dict:
    original = raw.decode("utf-8-sig")
    sections = section_blocks(original)
    title = re.search(r"(?m)^#\s+(.+)$", original)
    name = title[1].strip() if title else Path(path).stem
    name = re.sub(r"的做法$", "", name)
    ingredients = next((s["markdown"] for s in sections if "原料" in s["heading"]), "")
    calculation = next(
        (s["markdown"] for s in sections if s["heading"] in {"计算", "用量", "食材用量"}), ""
    )
    method = next(
        (s["markdown"] for s in sections if s["heading"] in {"操作", "步骤", "做法", "制作步骤"}),
        "",
    )
    notes = next((s["markdown"] for s in sections if "附加" in s["heading"]), "")
    inventory_rows = [
        re.sub(r"^[-*+]\s+", "", line)
        for line in ingredients.splitlines()
        if re.match(r"^[-*+]\s+", line)
    ]
    quantity_rows = [
        re.sub(r"^[-*+]\s+", "", line)
        for line in calculation.splitlines()
        if re.match(r"^[-*+]\s+", line)
    ]
    ingredient_rows = quantity_rows or inventory_rows
    external_links = sorted(set(re.findall(r"https?://[^\s)>]+", original)))
    flags = []
    if not ingredients:
        flags.append("ingredient_section_missing")
    if not method:
        flags.append("method_section_missing")
    if not calculation:
        flags.append("no_separate_quantity_section")
    if not quantity_rows:
        flags.append("quantity_section_has_no_list_rows")
    if "###" in method or "二选一" in method:
        flags.append("grouped_or_alternative_method_preserve_structure")
    if re.search(r"!\[[^\]]*\]\(", method):
        flags.append("method_contains_media_references_not_downloaded")
    if re.search(r"过夜|一夜|整夜", method) and re.search(r"肉|鱼|鸡|鸭|兔|虾|蟹", name):
        flags.append("overnight_animal_food_hold_requires_temperature_review")
    if external_links:
        flags.append("external_links_require_provenance_review")
    if re.search(
        r"(室温|常温).{0,18}(解冻|静置|放置|腌).{0,12}([3-9]|\d{2,})\s*小时|([3-9]|\d{2,})\s*小时.{0,12}(室温|常温)",
        original,
    ):
        flags.append("long_room_temperature_hold_requires_safety_review")
    if re.search(r"生腌|醉蟹|醉虾|刺身|生鱼片", original):
        flags.append("raw_animal_product_requires_safety_review")
    if re.search(r"高压锅|压力锅|空气炸锅|烤箱|微波炉|蒸箱|面包机", original):
        flags.append("special_equipment_source_supported")
    if re.search(r"适量|少许|凭感觉|看心情", calculation):
        flags.append("some_quantities_explicitly_unspecified")
    if re.search(r"TODO|待完善|未完成|占位", original, re.I):
        flags.append("source_incomplete_marker")
    description = original[title.end() if title else 0 : original.find("\n##")].strip()
    return {
        "source": "howtocook",
        "external_id": "howtocook-" + hashlib.sha256(path.encode()).hexdigest()[:16],
        "name": name,
        "language": "zh-Hans",
        "source_path": path,
        "source_url": f"{ROOT_URL}/blob/{REVISION}/{quote(path, safe='/')}",
        "revision_id": REVISION,
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "author": "HowToCook community contributors (Anduin2017/HowToCook)",
        "author_evidence_url": f"{ROOT_URL}/commits/{REVISION}/{quote(path, safe='/')}",
        "professional_credentials_verified": False,
        "license": "Unlicense",
        "license_url": f"{ROOT_URL}/blob/{REVISION}/LICENSE",
        "description_original": description,
        "ingredient_inventory_markdown": ingredients,
        "ingredient_inventory_rows": inventory_rows,
        "quantity_calculation_markdown": calculation,
        "quantity_rows": quantity_rows,
        "ingredients": [{"original": row} for row in ingredient_rows],
        "method_markdown": method,
        "method_groups": method_groups(method),
        "steps": action_blocks(method),
        "notes_markdown": notes,
        "sections_original": sections,
        "external_links": external_links,
        "extraction_flags": flags,
        "source_category": path.split("/")[1],
        "raw_markdown": original,
        "translation": None,
        "content_use_note": (
            "Source calorie estimates, nutritional and medical claims are unverified. "
            "Ingredient inventories may mix tools with food; quantity sections can omit "
            "ingredients present in the method. Final culinary and mapping review is required."
        ),
        "review_status": "unreviewed_candidate",
        "cuisine": None,
    }


def apply_selection(candidates: list[dict], decisions: list[dict]) -> list[dict]:
    """Replay a frozen human/agent pilot decision record; never auto-accept."""
    known = {candidate["external_id"]: candidate for candidate in candidates}
    if len({row["external_id"] for row in decisions}) != len(decisions):
        raise ValueError("Duplicate selection decision")
    if set(known) != {row["external_id"] for row in decisions}:
        raise ValueError("Selection must account for the entire pinned candidate set")
    selected = []
    for row in decisions:
        candidate = known[row["external_id"]]
        if row["raw_sha256"] != candidate["raw_sha256"]:
            raise ValueError("Selection evidence no longer matches the original source")
        if row["decision"] != "shortlisted":
            continue
        result = dict(candidate)
        result.update(row["shortlist_metadata"])
        result["extraction_flags"] = list(candidate["extraction_flags"]) + row.get(
            "additional_flags", []
        )
        selected.append(result)
    return sorted(selected, key=lambda candidate: candidate["source_path"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument(
        "--selection", type=Path, help="Frozen pilot decision JSON; no auto-acceptance"
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    tree_file = args.output / "tree.json"
    if not tree_file.exists():
        if args.offline:
            raise FileNotFoundError(tree_file)
        tree_file.write_bytes(download(API_URL + f"git/trees/{REVISION}?recursive=1"))
    tree = json.loads(tree_file.read_text("utf-8"))
    if tree["sha"] != REVISION or tree.get("truncated"):
        raise ValueError("The pinned source tree was not acquired completely")
    paths = [
        node["path"]
        for node in tree["tree"]
        if node["path"].startswith("dishes/") and node["path"].endswith(".md")
    ]
    paths += ["LICENSE", "README.md"]

    def acquire(path):
        target = source_target(args.output, path)
        url = RAW_URL + quote(path, safe="/")
        if not target.exists():
            if args.offline:
                raise FileNotFoundError(target)
            raw = download(url)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        raw = target.read_bytes()
        node = next(n for n in tree["tree"] if n["path"] == path)
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        if blob != node["sha"]:
            raise ValueError(f"Bytes do not match the pinned Git object: {path}")
        return (
            path,
            raw,
            {
                "path": path,
                "url": url,
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "git_blob_sha": blob,
            },
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        acquired = list(pool.map(acquire, sorted(paths)))
    candidates = [extract(raw, path) for path, raw, _ in acquired if path.startswith("dishes/")]
    dump(
        args.output / "source-manifest.json",
        {
            "repository": ROOT_URL,
            "revision": REVISION,
            "generated_at": datetime.now(UTC).isoformat(),
            "files": [item[2] for item in acquired],
        },
    )
    dump(args.output / "all-candidates.json", candidates)
    if args.selection:
        decisions = json.loads(args.selection.read_text("utf-8"))
        dump(args.output / "shortlist-candidates.json", apply_selection(candidates, decisions))
    dump(
        args.output / "source-summary.json",
        {
            "revision": REVISION,
            "recipe_files": len(candidates),
            "markdown_bytes": sum(len(item[1]) for item in acquired),
            "complete_section_candidates": sum(
                bool(c["ingredient_inventory_markdown"] and c["steps"]) for c in candidates
            ),
            "no_translation_invented": True,
            "published_license": "Unlicense",
            "license_url": f"{ROOT_URL}/blob/{REVISION}/LICENSE",
        },
    )
    print(
        json.dumps({"candidates": len(candidates), "output": str(args.output)}, ensure_ascii=False)
    )


if __name__ == "__main__":
    main()
