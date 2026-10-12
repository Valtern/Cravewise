"""Reproduce the reviewed expansion from frozen sources and explicit AI decisions.

No network, database mutation, price generation or model inference occurs here.
"""

import gzip
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urljoin

from app.core.recipe_quality import POLICY as QUALITY_POLICY
from app.data.ingestion.parsers import digest

ROOT = Path(__file__).parent
DATA = ROOT.parent.parent / "app" / "data"
COMMIT = "9d4a31a040eedd61e4fb608cb0c114ff9a7c4dd2"
POLICY = "catalog-expansion-ai-curation-v1"


def write_json(path: Path, value, *, compressed: bool = False):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    path.write_bytes(gzip.compress(raw, mtime=0) if compressed else raw)


def community_method(candidate: dict) -> str:
    raw = candidate["raw_markdown"]
    start = re.search(r"(?mi)^## .*?(?:directions|instructions|method|preparation).*?$", raw)
    if not start:
        raise ValueError(f"Missing cooking method: {candidate['external_id']}")
    method = raw[start.start() :]
    # Images are not distributed. Preserve the source's text, section boundaries,
    # nested actions and notes. Source main lists sometimes number every item 1.
    method = re.sub(r"!\[[^]]*\]\([^)]*\)", "", method)
    method = re.sub(
        r"(?<!!)\[([^]]+)\]\((/[^ )]+)\)",
        lambda m: f"{m[1]} ({urljoin(candidate['source_url'], m[2])})",
        method,
    )
    n = 0
    lines = []
    for line in method.splitlines():
        if re.match(r"^\d+\.\s+", line):
            n += 1
            line = re.sub(r"^\d+\.", f"{n}.", line)
        elif re.match(r"^\s+\d+\.\s+", line):
            line = re.sub(r"^(\s+)\d+\.", r"\1-", line)
        lines.append(line)
    return "\n".join(lines).strip()


def numbered_method(candidate: dict, decision: dict) -> str:
    if candidate["source"] == "basedcooking":
        return community_method(candidate)
    steps = decision.get("corrected_steps", candidate["steps"])
    if not steps:
        raise ValueError("An accepted recipe has no cooking steps")
    # A note embedded after the final action remains a note, not a cooking step.
    method = "\n\n".join(f"{n}. {text}" for n, text in enumerate(steps, 1))
    method = re.sub(r"\s+Note: ", "\n\nNotes:\n", method)
    notes = decision.get("corrected_notes", candidate.get("notes", []))
    if notes:
        method += "\n\nNotes:\n" + "\n\n".join(notes)
    return method


def license_for(candidate: dict) -> dict:
    source = candidate["source"]
    changes = (
        "Source text retained; cooking actions numbered and nested actions formatted as bullets. "
        "Ingredient identities and source-supported alternatives reviewed separately. "
        "Original measures retained; missing quantities and product composition stay explicit. "
        "No photographs, logos or endorsement claims copied."
    )
    if source == "basedcooking":
        return {
            "name": "Unlicense (pinned source repository)",
            "url": f"https://github.com/LukeSmithxyz/based.cooking/blob/{COMMIT}/LICENSE.md",
            "attribution": f"{candidate['author'] or 'Based Cooking contributors'}; Based Cooking",
            "history_url": f"https://github.com/LukeSmithxyz/based.cooking/commit/{COMMIT}",
            "images_copied": False,
            "changes": changes,
        }
    if source == "usda":
        return {
            "name": "ICN published educational-material terms; USDA standardized recipe collection",
            "url": "https://theicn.org/icn-resource-search/",
            "attribution": "USDA; Institute of Child Nutrition, University of Mississippi",
            "terms_summary": (
                "Free educational copies; not printed for resale; retain ICN and USDA identifiers. "
                "No blanket public-domain claim about the partner website."
            ),
            "history_url": candidate["source_url"],
            "images_copied": False,
            "changes": changes,
        }
    return {
        "name": "NHLBI public-domain content policy, subject to its stated exceptions",
        "url": "https://www.nhlbi.nih.gov/about/contact/trademark-branding-and-logo",
        "attribution": (
            "National Heart, Lung, and Blood Institute; National Institutes of Health; "
            "U.S. Department of Health and Human Services."
        ),
        "history_url": candidate["source_url"],
        "additional_attribution": [
            {
                "credit": (
                    "Cookbook development team includes chef David Kamen; publication "
                    "acknowledgments describe institutional recipe testing. Dinners also includes "
                    "legacy recipes; individual chef authorship is not asserted for each recipe."
                ),
                "url": candidate["source_url"].split("#")[0] + "#page=10",
            }
        ],
        "images_copied": False,
        "changes": changes,
    }


def ingredient_rows(decision: dict) -> list[dict]:
    result = []
    for item in decision["ingredients"]:
        original = item["original"]
        measure = re.sub(r"\bC\b", "cup", original)
        measure = re.sub(r"\btable spoon\b", "tablespoon", measure, flags=re.I)
        row = {
            "canonical": item["canonical"],
            "quantity": None,
            "unit": item["unit"],
            "original": original,
            "source_measure": measure,
            "is_optional": item.get("is_optional", False),
            "identity_rule": "explicit-source-form-review-v1",
            "quantity_policy": "source-measure-pantry-required",
        }
        # Never let the existing leading-measure parser price only the first
        # part of a combined amount. Parenthetical equivalents are not sums.
        prefix = measure.split("(", 1)[0]
        combined = re.search(
            r"\b(?:lb|lbs|pounds?|cups?|tbsp|tsp)\.?\s*(?:\+|and)?\s*"
            r"\d[\d /¼½¾⅓⅔⅛⅜⅝⅞.]*\s*(?:oz|ounces?|cups?|tbsp|tsp)\b",
            prefix,
            re.I,
        )
        if combined or item.get("quantity_requires_manual_review"):
            row["quantity_requires_manual_review"] = True
        if item.get("shared_source_row"):
            row["shared_source_row"] = True
        result.append(row)
    return result


def build(inputs: dict) -> tuple[dict, list[dict], dict]:
    baseline = inputs["canonical_start"]
    canonical = {i["name"]: dict(i) for i in baseline} if isinstance(baseline, list) else baseline
    original_names = set(canonical)
    for entry in inputs["sources"].values():
        if entry["review"]["partial"]:
            raise ValueError("Incomplete source review")
        for item in entry["review"]["new_ingredients"]:
            name = item["name"]
            if name in original_names:
                raise ValueError("Expansion may not overwrite an existing identity")
            current = canonical.setdefault(name, {**item, "tags": [], "uncertain_restrictions": []})
            if current["unit"] != item["unit"]:
                raise ValueError(f"Incompatible canonical unit: {name}")
            for field in ("tags", "uncertain_restrictions"):
                current[field] = sorted(set(current[field]) | set(item.get(field, [])))
    recipes, quality, counts = [], [], {}
    for source, entry in inputs["sources"].items():
        candidates = {c["external_id"]: c for c in entry["candidates"]}
        decisions = entry["review"]["decisions"]
        if len(decisions) != len(candidates) or len({d["external_id"] for d in decisions}) != len(
            decisions
        ):
            raise ValueError("Source decisions are incomplete or duplicated")
        counts[source] = dict(Counter(d["status"] for d in decisions))
        for decision in decisions:
            if decision["status"] != "accepted":
                continue
            c = candidates[decision["external_id"]]
            source_url = decision.get("corrected_source_url", c["source_url"])
            ingredients = ingredient_rows(decision)
            name = re.sub(r" USDA Recipe for (?:Family Child Care Homes|Homes)$", "", c["name"])
            data = {
                "source": source,
                "external_id": c["external_id"],
                "name": name,
                "page_title": c["name"],
                "source_url": source_url,
                "revision_url": source_url,
                "revision_id": COMMIT
                if source == "basedcooking"
                else c.get("revision_id", c.get("book")),
                "fetched_at": "2026-10-12",
                "instructions": numbered_method(c, decision),
                "ingredients": ingredients,
                "issues": [],
                "normalization_policy": POLICY,
                "original_source": c,
                "source_correction": {
                    k: v
                    for k, v in decision.items()
                    if k.startswith(("corrected_", "source_pdf", "method_correction", "equipment_"))
                },
                "preparation_note": (
                    "Costs cover the source batch. Prep time, where present, is source-reported "
                    "preparation only; follow the full method for cooking, resting and chilling "
                    "times. Unknown quantities and prices are not treated as zero."
                ),
                "license": license_for(c),
            }
            data["content_hash"] = digest(data)
            tags, uncertainty = set(decision["tags"]), set(decision["uncertain_restrictions"])
            for item in ingredients:
                tags.update(canonical[item["canonical"]]["tags"])
                uncertainty.update(canonical[item["canonical"]].get("uncertain_restrictions", []))
            review = {
                "source": source,
                "external_id": c["external_id"],
                "content_hash": data["content_hash"],
                "servings": decision["servings"],
                "prep_minutes": decision["prep_minutes"],
                "tags": sorted(tags),
                "uncertain_restrictions": sorted(uncertainty),
                "restrictions_reviewed": True,
                "rights_reviewed": True,
                "rights_review_note": "Published source license and attribution recorded at "
                + data["license"]["url"]
                + ". This legacy validation field records that license citation, "
                "not a separate permission investigation.",
            }
            recipes.append({"data": data, "review": review})
            quality.append(
                {
                    "source": source,
                    "external_id": c["external_id"],
                    "name": name,
                    "content_hash": data["content_hash"],
                    "category": decision["category"],
                    "reason": decision["reason"],
                }
            )
    used = {i["canonical"] for r in recipes for i in r["data"]["ingredients"]}
    additions = [canonical[n] for n in sorted(used - original_names)]
    return (
        {"policy": POLICY, "recipes": recipes, "audit": counts},
        additions,
        {"policy": QUALITY_POLICY, "decisions": quality},
    )


def main():
    inputs = json.loads(gzip.decompress((ROOT / "review_inputs.json.gz").read_bytes()))
    bundle, ingredients, quality = build(inputs)
    write_json(DATA / "expansion_catalog.json.gz", bundle, compressed=True)
    write_json(DATA / "expansion_ingredients.json", ingredients)
    write_json(DATA / "expansion_quality_reviews.json", quality)
    print(
        json.dumps(
            {
                "accepted": len(bundle["recipes"]),
                "new_identities": len(ingredients),
                "dispositions": bundle["audit"],
            }
        )
    )


if __name__ == "__main__":
    main()
