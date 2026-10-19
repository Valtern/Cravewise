"""Bounded offline Hansik acquisition and source-faithful candidate extraction.

This is research discovery, never catalog approval or customer-request code.
Published copyright policies are recorded as evidence, not inferred permission.
Original HTML stays in the explicitly supplied research directory; no photographs
or other linked assets are fetched. Re-run extraction without --download offline.
"""

import argparse
import hashlib
import json
import re
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from lxml import html

BASE = "https://www.hansik.or.kr"
POLICY = BASE + "/contents/contentsDetail.do?cntntsSeq=27&menuSn=115"
INDEX = BASE + "/board/re/list/323?menuSn=193&language=en_US"
MAX_BYTES = 3_000_000
MAX_PAGES = 20
MAX_RECIPES = 220
FRACTIONS = {
    "¼": 0.25,
    "½": 0.5,
    "¾": 0.75,
    "⅓": 1 / 3,
    "⅔": 2 / 3,
    "⅛": 0.125,
    "⅙": 1 / 6,
}
SOURCE_NUMBER = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?[¼½¾⅓⅔⅛⅙]?|[¼½¾⅓⅔⅛⅙])"
AMOUNT = re.compile(rf"(?<!\S){SOURCE_NUMBER}(?:[~–-]{SOURCE_NUMBER})?(?=\s*[A-Za-z])")


def ingredient_expressions(groups: list[dict]) -> list[dict]:
    """Propose literal spans only; preserve source groups for ingredient review.

    Commas before quantities are reliable boundaries; unpunctuated quantity
    boundaries are explicitly provisional. Parenthesized weights/alternatives
    remain together. Wrapped fragments such as ', crushed' remain attached.
    """
    expressions = []
    for number, group in enumerate(groups):
        block = clean(" ".join(group["source_lines"]))
        if (group["heading"] or "").lower().lstrip("*").startswith("preparation"):
            expressions.append(
                {
                    "original": block,
                    "original_span": block,
                    "group": number,
                    "group_heading": group["heading"],
                    "start": 0,
                    "end": len(block),
                    "boundary_evidence": "source_preparation_note",
                    "segmentation_review_required": True,
                    "map_as_ingredient": False,
                }
            )
            continue
        boundaries = [(0, "source_group_start")]
        depth = 0
        depths = []
        for character in block:
            depths.append(depth)
            if character == "(":
                depth += 1
            elif character == ")":
                depth -= 1
        for match in AMOUNT.finditer(block):
            start = match.start()
            if not start or depths[start] != 0:
                continue
            # A trailing weight belongs to the preceding named food (e.g.
            # '1 canned sea snails 13 oz (400g) 2 oz (60g) dried pollack').
            rest = block[start:]
            if re.match(r"\d+(?:x|×)\d", rest):
                continue
            suffix = re.match(r"\S+\s*(?:oz|lb|g|kg)\s*\([^)]*\)\s*(.*)", rest)
            if suffix and (not suffix[1] or AMOUNT.match(suffix[1])):
                continue
            before = block[:start].rstrip()
            evidence = (
                "source_comma_before_quantity" if before.endswith(",") else "quantity_boundary"
            )
            boundaries.append((start, evidence))
        # Preserve source commas that introduce unquantified foods, but retain
        # preparation adjectives ('sesame seeds, crushed') with their food.
        for comma in re.finditer(r",\s*(?=\S)", block):
            start = comma.end()
            tail = block[start:]
            if depths[comma.start()] == 0 and not re.match(
                r"(?:crushed|peeled|trimmed|deveined|chopped|minced|ground|after|for)\b", tail, re.I
            ):
                boundaries.append((start, "source_top_level_comma"))
        for unknown in re.finditer(
            r"(?<!\S)(?:pinch of|princh of|vegetable oil(?= as needed)|"
            r"sesame oil(?= as needed)|salt(?=,| as needed| or soy))",
            block,
            re.I,
        ):
            start = unknown.start()
            if start and depths[start] == 0:
                last = max(point for point, _ in boundaries if point <= start)
                prefix = block[last:start].strip(" ,")
                if prefix.lower().endswith(("natural sea", "pinch of", "princh of")):
                    continue
                if re.fullmatch(
                    r"[\d¼½¾⅓⅔⅛ /.-]+\s*(?:cups?|tablespoons?|teaspoons?|oz|lb|g|kg|ml)",
                    prefix,
                    re.I,
                ):
                    continue
                boundaries.append((start, "explicit_unquantified_source_expression"))
        boundaries = sorted(dict(boundaries).items())
        boundaries.append((len(block), "end"))
        for index, (start, evidence) in enumerate(boundaries[:-1]):
            end = boundaries[index + 1][0]
            original_span = block[start:end]
            if original_span.strip(" ,"):
                expressions.append(
                    {
                        "original": original_span.strip(" ,"),
                        "original_span": original_span,
                        "group": number,
                        "group_heading": group["heading"],
                        "start": start,
                        "end": end,
                        "boundary_evidence": evidence,
                        "segmentation_review_required": evidence
                        in {"quantity_boundary", "explicit_unquantified_source_expression"},
                        "map_as_ingredient": True,
                    }
                )
    return expressions


def measurement_conflicts(blocks: list[str]) -> list[str]:
    pattern = re.compile(
        r"(?<![\d/])(\d+(?:[¼½¾⅓⅔⅛])?|[¼½¾⅓⅔⅛])"
        r"\s*(oz|lb)\s*[,\(]\s*(\d+(?:\.\d+)?)\s*(g|kg)",
        re.I,
    )
    conflicts = []
    for block in blocks:
        for match in pattern.finditer(block):
            raw_number = match[1]
            amount = 0
            for fraction, value in FRACTIONS.items():
                if fraction in raw_number:
                    amount += value
                    raw_number = raw_number.replace(fraction, "")
            amount += float(raw_number or 0)
            gram_equivalent = amount * (28.3495 if match[2].lower() == "oz" else 453.592)
            metric = float(match[3]) * (1000 if match[4].lower() == "kg" else 1)
            if abs(metric - gram_equivalent) / gram_equivalent > 0.2:
                conflicts.append(match[0])
    return conflicts


def quality_review(candidate: dict) -> dict:
    """AI-assisted source suitability ledger, prior to mapping/catalog review."""
    number = int(candidate["external_id"].split("-")[1])
    category = {
        "Bap": "main_dish",
        "Gui": "main_dish",
        "Tang": "main_dish",
        "Jjim": "main_dish",
        "Myeon": "main_dish",
        "Kimchi": "side_dish",
        "Jeon": "snack",
        "Jeongol": "main_dish",
        "Jjigae": "main_dish",
        "Guk": "main_dish",
        "Sukchae": "side_dish",
        "Eumcheongryu": "beverage",
        "Juk": "breakfast",
        "Bokkeum": "main_dish",
        "Hoe": "side_dish",
        "Tteok": "dessert",
        "Jang": "component",
        "Jorim": "side_dish",
        "Saengchae": "side_dish",
        "Hangwa": "dessert",
        "Jeotgal": "component",
    }[candidate["source_category"]]
    overrides = {
        56767: "side_dish",
        56962: "main_dish",
        56970: "side_dish",
        56958: "side_dish",
        56957: "side_dish",
        56956: "side_dish",
        56940: "side_dish",
        56938: "side_dish",
        56937: "main_dish",
        56935: "side_dish",
        56929: "snack",
        56928: "side_dish",
        56926: "side_dish",
        56903: "snack",
        56902: "snack",
        56898: "main_dish",
        56897: "main_dish",
        56896: "main_dish",
        56888: "side_dish",
        56848: "side_dish",
        56799: "component",
        56792: "side_dish",
        56791: "side_dish",
        56756: "component",
    }
    category = overrides.get(number, category)
    reasons = []
    disposition = "eligible_for_mapping_review"
    if number in {56864, 56863}:
        disposition = "rejected_home_suitability"
        reasons.append(
            "Pufferfish instructions begin by cutting fish; specialist toxin controls "
            "and a specified safe prepared product are absent. Unsuitable beginner acquisition."
        )
    raw_preparations = {56974, 56978, 56977, 56976, 56975, 56973, 56957, 56956, 56835, 56822, 56821}
    if number in raw_preparations:
        disposition = "quarantined"
        reasons.append("Raw fish, shellfish, crab or beef preparation lacks a cook-through step.")
    preservation = {
        56994: "Malt/rice method keeps rice at 40 C for 5–6 hours; hold for safety review.",
        56991: "Citrus/sugar preservation says 'maturate' without time or storage conditions.",
        56989: "Green-plum syrup matures three months without temperature/storage controls.",
        56961: "Home shrimp fermentation; preservation controls require specialist review.",
        56960: "Home anchovy fermentation; preservation controls require specialist review.",
        56959: "Raw oyster fermentation; hold for safety and preservation review.",
        56958: "Garlic held at room temperature one week then claimed edible one year; "
        "storage/acidity controls unresolved.",
        56954: "Long home fermented gochujang; substantial component, not everyday meal expansion.",
        56953: "Long home fermented soybean paste; substantial preservation process unresolved.",
        56952: "Long home fermented soy sauce; substantial preservation process unresolved.",
        56941: "20 kg cabbage and 20 L brine batch; not an ordinary home-serving import.",
        56947: "Wrapped kimchi includes seafood and a major source weight-equivalence conflict.",
        56983: "Flower species and reversed wet/dry flour water directions need resolution.",
        56969: "One source page combines two independent namul dishes; not one normalized recipe.",
        56968: "One page combines three independent namul dishes; not one normalized recipe.",
        56933: "One source page combines shrimp and mushroom fritters; overlaps assorted jeon.",
        56924: "English title says yellow corvina while Korean title identifies byeongeo "
        "(pomfret); species identity needs source reconciliation.",
        56842: "Publisher says omit steps 1 and 2 but counts that note as a list item; "
        "step cross-reference must be resolved without silently changing the method.",
        56802: "Soaked bracken has a short initial boil; ingredient form/safety needs review.",
    }
    if number in preservation:
        disposition = "quarantined"
        reasons.append(preservation[number])
    reserves = {
        56971: "Twenty-action nine-section platter; labor intensive occasional preparation.",
        56876: "Requires charcoal in a special sinseollo cylinder pot and elaborate assembly.",
        56893: "Blood sausage stuffing and intestines soaked a day; equipment/handling unresolved.",
        56909: "Intestine trimming and cleaning; uncommon sourcing and extra handling.",
        56877: "Intestine hotpot; uncommon sourcing and extra handling.",
        56869: "Live loach handling and grinding/sieving fish; uncommon beginner workflow.",
        56856: "Tendon stock requires prolonged cooking and less common ingredient sourcing.",
        56855: "15 L stock and repeated multi-hour bone boiling; excessive ordinary home batch.",
        56854: "10 L bone/offal broth, repeated boiling; large batch and ingredient burden.",
        56892: "Pork hocks and long aromatic braise; valid occasional dish with sourcing burden.",
        56955: "Cooked beef gochujang is a useful component; source English title is misleading.",
        56919: "Marinated short-rib variant overlaps Sogalbigui; retain preferred simpler source.",
        56910: "Grilled marinated sliced beef overlaps Bulgogi; little additional discovery value.",
        56823: "Rice accompaniment variation of Japchae; cross-recipe overlap review.",
        56797: "Rice-bowl variation of Nakjibokkeum; cross-recipe overlap review.",
        56796: "Rice-bowl variation of Ojingeobokkeum; cross-recipe overlap review.",
        56851: "Combined rice-cake/dumpling soup overlaps Tteokguk and Mandutguk.",
        56804: "Stone-pot serving of Bibimbap; specialized vessel and variant overlap.",
        56816: "Bone-broth rice variation; depends on a long existing stock preparation.",
        56809: "Rice soup with blood sausage/offal; uncommon sourcing and existing component.",
        56799: "Scorched plain rice preparation has limited incremental recipe variety.",
        56756: "Plain white rice is a staple cooking preparation; low incremental catalog variety.",
        56791: "Plain mixed-grain rice; low priority next to five-grain vegetable/meal coverage.",
        56792: "Plain barley rice; limited incremental variety next to complete rice meals.",
        56988: "Plain steeped green tea; coherent beverage but limited new discovery value.",
    }
    if number in reserves and disposition == "eligible_for_mapping_review":
        disposition = "reserve_practicality_or_variant"
        reasons.append(reserves[number])
    conflicts = measurement_conflicts(candidate["ingredient_blocks_original"])
    if conflicts:
        if disposition == "eligible_for_mapping_review":
            disposition = "quarantined"
        reasons.append(
            "Source imperial/metric equivalences differ over 20%: " + "; ".join(conflicts)
        )
    if not candidate["ingredients"] or not candidate["steps"]:
        disposition = "quarantined"
        reasons.append("Missing ingredients or source cooking actions.")
    if not reasons:
        reasons.append(
            f"Coherent {category.replace('_', ' ')} from the institution's Korean collection; "
            "source provides quantities and sequential preparation/cooking actions."
        )
    return {
        "disposition": disposition,
        "proposed_category": category,
        "completeness": {
            "ingredient_groups": len(candidate["ingredient_groups_original"]),
            "action_items": len(candidate["steps"]),
            "serving_expression": candidate["serving_group"],
            "source_actions_present": bool(candidate["steps"]),
            "quantity_equivalence_conflicts": conflicts,
        },
        "everyday_usefulness": (
            "Good household source candidate; ingredient availability and price unresolved."
            if disposition == "eligible_for_mapping_review"
            else "See individual reservation or uncertainty."
        ),
        "reasons": reasons,
        "ingredient_segmentation": "Literal spans; quantity boundaries require mapping review.",
        "safety_limit": "AI source assessment; no physical cooking or independent chef validation.",
        "duplicate_scope": "Source variant triage only; cross-catalog review remains required.",
        "license_scope": "Policy recorded; no separate permissions project or inferred grant.",
        "final_catalog_acceptance": False,
    }


def clean(value: str) -> str:
    return " ".join(value.split())


def content(node) -> str:
    return clean(" ".join(node.itertext()))


def capture(root: Path, name: str, url: str, *, download: bool) -> bytes:
    path = root / name
    if path.exists():
        raw = path.read_bytes()
        manifest_path = root / "hansik-manifest.json"
        entry = None
        if manifest_path.exists():
            pinned = json.loads(manifest_path.read_text("utf-8"))
            entry = next((item for item in pinned["files"] if item["file"] == name), None)
            if entry and hashlib.sha256(raw).hexdigest() != entry["sha256"]:
                raise ValueError(f"Frozen source hash differs: {name}")
        if not download and entry is None:
            raise ValueError(f"Offline cache requires a pinned manifest entry: {name}")
        return raw
    if not download:
        raise FileNotFoundError(path)
    request = urllib.request.Request(
        url, headers={"User-Agent": "CraveWise bounded offline culinary research/0.8"}
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError(f"Source exceeds byte limit: {name}")
    path.write_bytes(raw)
    time.sleep(0.6)
    return raw


def extract(raw: bytes, external_id: int, source_url: str) -> dict:
    doc = html.fromstring(raw)
    areas = doc.xpath('//*[@id="recipePrintArea"]')
    if len(areas) != 1:
        raise ValueError(f"No unique recipe print area: {external_id}")
    area = areas[0]
    names = area.xpath('.//*[@id="hansik"]/div[1]/div/h4')
    ingredient_lists = area.xpath('.//ul[contains(@class,"list-ingredients")]')
    recipe = area.xpath('.//div[contains(concat(" ",@class," ")," recipe ")]')
    if len(names) != 1 or len(recipe) != 1:
        raise ValueError(f"Missing unique title/method: {external_id}")
    ingredient_blocks = [
        content(item) for group in ingredient_lists for item in group.xpath("./li")
    ]
    ingredient_groups = []
    for group in ingredient_lists:
        for item in group.xpath("./li"):
            nested = item.xpath("./ul|./ol")
            if nested:
                heading = clean(" ".join(item.xpath("./text()")))
                # Some publisher lists contain wrapped fragments (e.g. one
                # line 'toasted sesame seeds,' then 'crushed'). Retain both
                # leaf lines and full group text; do not imply each is a food.
                lines = [content(line) for subgroup in nested for line in subgroup.xpath("./li")]
                ingredient_groups.append({"heading": heading, "source_lines": lines})
            else:
                ingredient_groups.append({"heading": None, "source_lines": [content(item)]})
    sections = []
    # The publisher's headings and list-item groups define actions. Do not split
    # sentences or flatten cross-references within an action into new steps.
    for heading in recipe[0].xpath(".//h4"):
        label = content(heading)
        if label.upper().startswith(("INGREDIENT", "PHOTO", "※", "ORIGIN")):
            continue
        following = []
        for sibling in heading.itersiblings():
            if sibling.tag == "h4":
                break
            if sibling.tag in {"ol", "ul"}:
                following.extend(content(item) for item in sibling.xpath("./li"))
            elif sibling.tag == "p":
                following.append(content(sibling))
        if following:
            sections.append({"heading": label, "items": following})
    descriptions = area.xpath('.//*[@id="hansik"]/p')
    origin = area.xpath('.//span[@title="ORIGIN"]')
    category = area.xpath('.//i[contains(@class,"icon-folder")]/parent::li')
    serving = recipe[0].xpath('.//h4[starts-with(normalize-space(.),"INGREDIENTS")]')
    steps = [
        step
        for section in sections
        if section["heading"].upper() not in {"TIP", "TIPS", "NOTE", "NOTES"}
        for step in section["items"]
    ]
    flags = ["published_restrictive_copyright_policy", "institutional_not_individual_author"]
    if not ingredient_blocks or not steps:
        flags.append("incomplete_recipe")
    if len(ingredient_blocks) == 1:
        flags.append("ingredients_collapsed_by_publisher_review_required")
    if any(block.count("(") != block.count(")") for block in ingredient_blocks):
        flags.append("source_parenthesis_unbalanced_review_required")
    text = " ".join(ingredient_blocks + steps)
    if re.search(r"\b(raw (?:beef|fish|pork|chicken)|uncooked|sashimi|ferment)", text, re.I):
        flags.append("raw_or_fermentation_method_review")
    if re.search(r"\bpuffer\s*fish\b", text, re.I):
        flags.append("pufferfish_specialist_preparation_not_home_candidate")
    if re.search(r"\bazalea\b", text, re.I):
        flags.append("edible_flower_species_safety_review")
    if re.search(r"\bstep\s+\d|[①-⑳]", " ".join(steps), re.I):
        flags.append("source_step_cross_references_review_required")
    if re.search(r"\b(?:gosari|bracken)\b", text, re.I):
        flags.append("bracken_preparation_safety_review")
    candidate = {
        "source": "hansik",
        "external_id": f"hansik-{external_id}",
        "name": content(names[0]),
        "source_url": source_url,
        "language": "en",
        "translation": "Publisher-provided English; not agent translated",
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "raw_file": f"recipe-{external_id}-en.html",
        "author": "Korean Food Promotion Institute (institutional publisher)",
        "authorship": {
            "institution": "Korean Food Promotion Institute",
            "individual_developer": None,
            "evidence_url": source_url,
            "source_credit_original": content(origin[0]) if origin else None,
        },
        "cuisine": "Korean",
        "cuisine_evidence": (
            "Institution's Korean recipe collection; original source category retained"
        ),
        "source_category": content(category[0]).removeprefix("카테고리").strip()
        if category
        else None,
        "serving_group": content(serving[0]) if serving else None,
        "ingredients": [{"original": block} for block in ingredient_blocks if block],
        "ingredient_blocks_original": ingredient_blocks,
        "ingredient_groups_original": ingredient_groups,
        "ingredient_expressions": ingredient_expressions(ingredient_groups),
        "ingredient_source_block": "\n".join(ingredient_blocks),
        "method_sections": sections,
        "steps": steps,
        "preparation_steps_original": [
            item
            for section in sections
            if section["heading"].upper() == "PREPARATION"
            for item in section["items"]
        ],
        "cooking_steps_original": [
            item
            for section in sections
            if section["heading"].upper() == "COOKING"
            for item in section["items"]
        ],
        "tips_original": [
            item
            for section in sections
            if section["heading"].upper() in {"TIP", "TIPS"}
            for item in section["items"]
        ],
        "description": [content(node) for node in descriptions if content(node)],
        "license": {
            "label": "Published Hansik copyright policy; rights reserved and stated restrictions",
            "url": POLICY,
            "policy_original_file": "hansik-policy.html",
            "claims_reuse_permission": False,
            "note": (
                "Record policy evidence only. Do not infer unrestricted redistribution "
                "or use paraphrasing to claim permission."
            ),
        },
        "review_status": "unreviewed_candidate",
        "flags": flags,
    }
    candidate["quality_review"] = quality_review(candidate)
    return candidate


def run(root: Path, download: bool, native_titles: bool = False):
    root.mkdir(parents=True, exist_ok=True)
    captured = []
    raw_policy = capture(root, "hansik-policy.html", POLICY, download=download)
    captured.append({"file": "hansik-policy.html", "url": POLICY, "raw": raw_policy})
    discovered = {}
    for page in range(1, MAX_PAGES + 1):
        url = INDEX + f"&curPage={page}"
        name = f"index-en-{page:02}.html"
        raw = capture(root, name, url, download=download)
        captured.append({"file": name, "url": url, "raw": raw})
        doc = html.fromstring(raw)
        entries = doc.xpath('//a[contains(@onclick,"cl.page.viewSubmit(")]')
        added = 0
        for link in entries:
            external_id = int(re.search(r"viewSubmit\((\d+)", link.get("onclick"))[1])
            if external_id not in discovered:
                discovered[external_id] = content(link)
                added += 1
        paging = [
            int(value)
            for href in doc.xpath('//ul[contains(@class,"pagination")]//a/@href')
            for value in re.findall(r"listPaging\((\d+)\)", href)
        ]
        if len(discovered) > MAX_RECIPES:
            raise ValueError("Recipe discovery exceeds explicit bound")
        print(f"index {page}: {added} new, {len(discovered)} total", flush=True)
        if not added or not paging or max(paging) <= page:
            break
    native_names = {}
    if native_titles:
        for native_page in range(1, page + 1):
            url = BASE + f"/board/re/list/323?menuSn=193&curPage={native_page}"
            name = f"index-ko-{native_page:02}.html"
            raw = capture(root, name, url, download=download)
            captured.append({"file": name, "url": url, "raw": raw})
            doc = html.fromstring(raw)
            for link in doc.xpath('//a[contains(@onclick,"cl.page.viewSubmit(")]'):
                external_id = int(re.search(r"viewSubmit\((\d+)", link.get("onclick"))[1])
                native_names[external_id] = content(link)
            print(f"native index {native_page}", flush=True)
    candidates = []
    for external_id, title in discovered.items():
        url = BASE + f"/board/re/view/323?menuSn=193&bbsSeq={external_id}&language=en_US"
        name = f"recipe-{external_id}-en.html"
        raw = capture(root, name, url, download=download)
        captured.append({"file": name, "url": url, "raw": raw})
        candidate = extract(raw, external_id, url)
        candidate["native_name"] = native_names.get(external_id)
        if candidate["name"] != title:
            raise ValueError(f"Title differs from index: {title}, {candidate['name']}")
        candidates.append(candidate)
        print(f"recipe {len(candidates)}: {title}", flush=True)
    manifest = {
        "acquired_at_utc": (
            json.loads((root / "hansik-manifest.json").read_text("utf-8"))["acquired_at_utc"]
            if (root / "hansik-manifest.json").exists()
            else datetime.now(UTC).isoformat()
        ),
        "source_index": INDEX,
        "candidates": len(candidates),
        "max_pages": MAX_PAGES,
        "native_title_index_included": native_titles,
        "max_recipes": MAX_RECIPES,
        "photos_downloaded": False,
        "files": [
            {
                "file": item["file"],
                "url": item["url"],
                "bytes": len(item["raw"]),
                "sha256": hashlib.sha256(item["raw"]).hexdigest(),
            }
            for item in captured
        ],
    }
    for filename, data in (
        ("hansik-candidates.json", candidates),
        ("hansik-manifest.json", manifest),
        (
            "hansik-quality-ledger.json",
            [
                {
                    "external_id": item["external_id"],
                    "name": item["name"],
                    "native_name": item.get("native_name"),
                    "source_url": item["source_url"],
                    **item["quality_review"],
                }
                for item in candidates
            ],
        ),
    ):
        (root / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", "utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--download", action="store_true", help="explicit live-source acquisition")
    parser.add_argument(
        "--native-titles", action="store_true", help="also capture Korean index titles"
    )
    args = parser.parse_args()
    run(args.destination, args.download, args.native_titles)
