"""Offline extraction of pinned source files; never imported by the customer API.

Research dependencies: lxml and pypdf. Downloaded originals stay outside Git.
Extraction is candidate discovery, NOT acceptance or ingredient identity review.
"""

import argparse
import hashlib
import json
import re
import tarfile
import zipfile
from pathlib import Path

from lxml import html


def clean(text: str) -> str:
    return " ".join(text.split())


def nodes(document, name: str):
    return document.xpath(
        './/*[contains(concat(" ", normalize-space(@class), " "), $name)]',
        name=f" {name} ",
    )


def text(node) -> str:
    return clean(" ".join(node.itertext()))


def continued_pages(pages: list[str], start: int, title: str) -> str:
    """Follow explicit continuation headings; do not infer missing directions."""
    folded = re.sub(r"\W", "", title.lower())
    selected = [pages[start]]
    for page in pages[start + 1 : start + 4]:
        if "(continued)" not in page.lower():
            continue
        if folded not in re.sub(r"\W", "", page.lower()):
            continue
        selected.append(page)
    lines = []
    for page in selected:
        for line in page.splitlines():
            if "deliciously" in line.lower() and "healthy" in line.lower():
                continue
            if re.match(r"^continued on page \d+", line.strip(), re.I):
                continue
            if "(continued)" in line.lower() and folded in re.sub(r"\W", "", line.lower()):
                continue
            lines.append(line)
    return "\n".join(lines)


def usda_posts(root: Path) -> list[dict]:
    result = []
    for path in sorted(root.glob("icn-home-posts-*.json")):
        for post in json.loads(path.read_text("utf-8")):
            document = html.fromstring(post["content"]["rendered"])
            groups = nodes(document, "wprm-recipe-ingredients-container")
            methods = nodes(document, "wprm-recipe-instruction-text")
            if not groups or not methods:
                continue
            # Responsive and serving-size tabs repeat ingredient containers.
            # Family home pages explicitly provide a six-serving group. Never
            # scale a school/centre batch or infer its quantities from labels.
            ingredients = []
            for row in nodes(groups[0], "wprm-recipe-ingredient"):
                fields = {}
                for key in ("amount", "unit", "name", "notes"):
                    found = nodes(row, f"wprm-recipe-ingredient-{key}")
                    fields[key] = text(found[0]) if found else ""
                ingredients.append({"original": text(row), **fields})
            names = nodes(document, "wprm-recipe-name")
            notes = nodes(document, "wprm-recipe-notes")
            result.append(
                {
                    "source": "usda",
                    "external_id": f"icn-home-{post['id']}",
                    "name": text(names[0]) if names else post["title"]["rendered"],
                    "source_url": post["link"],
                    "revision_id": post["modified_gmt"],
                    "raw_sha256": hashlib.sha256(post["content"]["rendered"].encode()).hexdigest(),
                    "ingredients": ingredients,
                    "steps": [text(n) for n in methods],
                    "notes": [text(n) for n in notes],
                    "categories": post["categories"],
                    "serving_group": [text(n) for n in nodes(groups[0], "wprm-recipe-group-name")],
                    "author": "USDA standardized recipe collection; hosted by ICN",
                    "description": [text(n) for n in nodes(document, "wprm-recipe-summary")],
                }
            )
    return result


def based_recipes(root: Path) -> list[dict]:
    result = []
    with tarfile.open(root / "based.tar.gz") as archive:
        for member in sorted(archive.getmembers(), key=lambda m: m.name):
            if "/content/" not in member.name or not member.name.endswith(".md"):
                continue
            slug = Path(member.name).stem
            if slug.startswith("_"):
                continue
            raw = archive.extractfile(member).read().decode("utf-8")
            sections = re.split(r"(?m)^## +", raw)
            ingredient = next((s for s in sections if s.startswith("Ingredients")), "")
            method = next((s for s in sections if s.startswith(("Directions", "Instructions"))), "")
            title = re.search(r"(?m)^title: *(.*)$", raw)
            author = re.search(r"(?m)^author: *(.*)$", raw)
            result.append(
                {
                    "source": "basedcooking",
                    "external_id": slug,
                    "name": title[1].strip("\"'") if title else slug,
                    "source_url": f"https://based.cooking/{slug}/",
                    "raw_sha256": hashlib.sha256(raw.encode()).hexdigest(),
                    "author": author[1].strip("\"'") if author else None,
                    "ingredients": [
                        {"original": line[2:].strip()}
                        for line in ingredient.splitlines()
                        if line.startswith(("- ", "* "))
                    ],
                    "steps": method.splitlines()[1:] if method else [],
                    "raw_markdown": raw,
                }
            )
    return result


def nhlbi_recipes(root: Path) -> list[dict]:
    from pypdf import PdfReader

    result = []
    for book, publication in (("family", "10-7531"), ("dinners", "10-2921")):
        pages = [page.extract_text() for page in PdfReader(root / f"nih-{book}.pdf").pages]
        with zipfile.ZipFile(root / f"nih-{book}.epub") as epub:
            for member in sorted(epub.namelist()):
                if not member.endswith(".xhtml"):
                    continue
                document = html.fromstring(epub.read(member))
                headings = nodes(document, "introm")
                expected_steps = [
                    text(n)
                    for n in document.xpath("//p[not(@class)]")
                    if re.match(r"^1[. ]", text(n))
                ]
                if not headings or not expected_steps:
                    continue
                name = text(headings[0])
                folded = re.sub(r"\W", "", name.lower())
                matched = [
                    (i, p)
                    for i, p in enumerate(pages)
                    if folded in re.sub(r"\W", "", p[:240].lower())
                    and re.search(r"(?m)^1\.?\s+[A-Z]", p)
                ]
                if len(matched) > 1:
                    matched.sort(key=lambda pair: re.sub(r"\W", "", pair[1].lower()).find(folded))
                    if re.sub(r"\W", "", matched[0][1].lower()).find(folded) < re.sub(
                        r"\W", "", matched[1][1].lower()
                    ).find(folded):
                        matched = matched[:1]
                record = {
                    "source": "nhlbi",
                    "external_id": f"{publication}-{Path(member).stem}",
                    "name": name,
                    "epub_member": member,
                    "source_url": f"https://www.nhlbi.nih.gov/sites/default/files/publications/{publication}.pdf",
                    "book": book,
                    "author": "David Kamen and NHLBI cookbook development team",
                    "ingredients": [],
                    "steps": [],
                    "notes": [],
                    "extraction_issues": [],
                }
                if len(matched) != 1:
                    record["extraction_issues"].append("PDF page match is not unique")
                    result.append(record)
                    continue
                page, raw = matched[0]
                raw = continued_pages(pages, page, name)
                record["source_url"] += f"#page={page + 1}"
                record["raw_sha256"] = hashlib.sha256(raw.encode()).hexdigest()
                lines = [clean(line) for line in raw.splitlines() if clean(line)]
                first = re.sub(r"^1[. ]+", "", expected_steps[0]).split()[0]
                starts = [
                    i
                    for i, line in enumerate(lines)
                    if re.match(rf"^1\.? +{re.escape(first)}\b", line)
                ]
                if not starts:
                    starts = [
                        i
                        for i, line in enumerate(lines)
                        if re.match(r"^1\.? +[A-Z][a-z]+\b", line)
                        and not re.match(r"^1 +(?:Tbsp|Tsp|Cup|Dash|Pinch)\b", line)
                    ]
                if len(starts) != 1:
                    record["extraction_issues"].append("First PDF step not uniquely located")
                    result.append(record)
                    continue
                start = starts[0]
                ingredient_start = next(
                    (
                        i
                        for i, line in enumerate(lines[:start])
                        if re.match(r"^(?:[\d¼½¾⅓⅔⅛⅜⅝⅞]|Nonstick|Non-stick)", line)
                        and not ("deliciously" in line or "time:" in line)
                    ),
                    None,
                )
                if ingredient_start is None:
                    record["extraction_issues"].append("Missing PDF ingredients")
                    result.append(record)
                    continue
                ingredients = []
                for line in lines[ingredient_start:start]:
                    if ingredients and ingredients[-1]["original"].count("(") > ingredients[-1][
                        "original"
                    ].count(")"):
                        ingredients[-1]["original"] += " " + line
                    elif re.match(r"^(?:[\d¼½¾⅓⅔⅛⅜⅝⅞]|Nonstick|Non-stick|Cooking spray)", line):
                        ingredients.append({"original": line})
                    elif line.startswith("For ") and line.endswith(":"):
                        continue
                    elif ingredients:
                        ingredients[-1]["original"] += " " + line
                end = next(
                    (
                        i
                        for i in range(start + 1, len(lines))
                        if lines[i].lower().startswith(("yield:", "prep time:", "each serving"))
                    ),
                    len(lines),
                )
                method = "\n".join(lines[start:end])
                parts = list(re.finditer(r"(?m)^(\d{1,2})\.? +(?=[A-Z])", method))
                numbers = [int(p[1]) for p in parts]
                if numbers != list(range(1, len(parts) + 1)):
                    record["extraction_issues"].append("PDF cooking step order is ambiguous")
                record["ingredients"] = ingredients
                record["steps"] = [
                    clean(method[p.end() : parts[i + 1].start() if i + 1 < len(parts) else None])
                    for i, p in enumerate(parts)
                ]
                record["raw_pdf_text"] = raw
                record["servings_text"] = next(
                    (
                        clean(raw[m.end() : m.end() + 60])
                        for m in re.finditer(r"yield:\s*", raw, re.I)
                    ),
                    "",
                )
                record["epub_ingredients"] = [
                    text(n)
                    for n in nodes(document, "orangeh3")
                    if n.xpath(".//strong") and not n.xpath(".//em")
                ]
                record["extraction_issues"] += (
                    ["Replacement character in PDF"] if "\ufffd" in raw else []
                )
                result.append(record)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    records = usda_posts(args.sources) + based_recipes(args.sources) + nhlbi_recipes(args.sources)
    args.output.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", "utf-8")
    from collections import Counter

    print(dict(Counter(r["source"] for r in records)))
    print("extraction_issues", sum(bool(r.get("extraction_issues")) for r in records))


if __name__ == "__main__":
    main()
