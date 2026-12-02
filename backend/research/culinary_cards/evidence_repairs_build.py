"""Build the historic repair manifest from pinned source and USDA portion evidence."""

import argparse
import csv
import json
import re
from collections import Counter
from decimal import Decimal, localcontext
from hashlib import sha256
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile

from app.core.quantity_estimates import usable_quantity_estimate
from app.data.ingestion.mappings import CANONICAL
from app.data.promote_evidence_repairs import MANIFEST, POLICY, recipe_binding
from app.data.quantity_model import FRACTIONS, INPUTS, NUMBER, number, part_for
from research.phase1.snapshot import candidates, load

SNAPSHOT = Path(__file__).resolve().parents[1] / "asian_catalog/catalog_expanded.json.gz"
AUDIT = Path(__file__).with_name("evidence_repairs_restrictions.json")
NIST = "https://www.nist.gov/pml/owm/metric-si/metric-kitchen/metric-kitchen-cooking-measurement-equivalencies"
NIST_MASS = "https://www.nist.gov/pml/owm/si-units-mass"
MAFF = "https://www.maff.go.jp/chushi/syokuiku/katudou/attach/pdf/oyakudati-18.pdf"
FRACTIONS = FRACTIONS | {"⁄": "/", "⅙": " 1/6", "⅚": " 5/6", "⅕": " 1/5"}
AMOUNT = rf"(?P<lo>{NUMBER})(?:\s*[-–—~～]\s*(?P<hi>{NUMBER}))?"
VOLUME = {
    "cup": ("cup", "240"),
    "cups": ("cup", "240"),
    "c": ("cup", "240"),
    "tablespoon": ("tbsp", "15"),
    "tablespoons": ("tbsp", "15"),
    "tbsp": ("tbsp", "15"),
    "tblsp": ("tbsp", "15"),
    "teaspoon": ("tsp", "5"),
    "teaspoons": ("tsp", "5"),
    "tsp": ("tsp", "5"),
    "fl oz": ("fl oz", "30"),
    "quart": ("quart", "950"),
    "quarts": ("quart", "950"),
}

# The pattern checks the authored food form before the pinned portion can be used.
# Count donors with sizes are tied to the source size, except the stated average proxies.
PORTIONS = {
    "allspice": {"tsp": (88417, r"allspice"), "tbsp": (88418, r"allspice")},
    "bell pepper": {"count": (86626, r"^green pepper, cut into strips$")},
    "chili powder": {"tsp": (88427, r"chill?i powder"), "tbsp": (88428, r"chill?i powder")},
    "chive": {
        "tsp": (85840, r"chopped.*chives|chives.*chopped"),
        "tbsp": (85839, r"chopped.*chives|chives.*chopped"),
    },
    "clove": {
        "tsp": (88431, r"cloves.*ground|ground.*cloves"),
        "tbsp": (88432, r"cloves.*ground|ground.*cloves"),
    },
    "coriander leaf": {"cup": (85844, r"cilantro|fresh coriander"), "tbsp": (85844, r"cilantro")},
    "curry powder": {"tsp": (87546, r"curry powder"), "tbsp": (87547, r"curry powder")},
    "chicken breast": {"count": (87920, r"^boneless skinless chicken breasts?$")},
    "dried onion": {"tbsp": (85873, r"onion.*(?:dried|dehydrated)|(?:dried|dehydrated).*onion")},
    "dried parsley": {
        "tsp": (87558, r"parsley.*(?:dried|dry)|(?:dried|dry).*parsley"),
        "tbsp": (87559, r"parsley.*(?:dried|dry|flakes)|(?:dried|dry).*parsley"),
    },
    "dried sage": {"tsp": (87570, r"sage.*ground|ground.*sage")},
    "flour tortilla": {"count": (92180, r"tortillas?[, ]+6[- ]inch")},
    "frozen corn": {
        "cup": (83030, r"frozen.*corn|corn.*frozen"),
        "tbsp": (83030, r"frozen.*corn|corn.*frozen"),
    },
    "green onion": {
        "cup": (85878, r"green onions?|scallions?"),
        "tbsp": (85879, r"green onions?|scallions?"),
        "tsp": (85879, r"green onions?|scallions?"),
    },
    "mustard powder": {
        "tsp": (87556, r"mustard.*(?:powder|dry|ground)|(?:dry|ground).*mustard"),
        "tbsp": (87557, r"mustard.*(?:powder|dry|ground)|(?:dry|ground).*mustard"),
    },
    "parmesan cheese": {
        "tbsp": (92515, r"shredded.*parmesan|parmesan.*shredded"),
        "cup": (92515, r"shredded.*parmesan|parmesan.*shredded"),
    },
    "peanut butter": {"tbsp": (94049, r"peanut butter"), "cup": (94050, r"peanut butter")},
    "plantain": {"count": (82681, r"^(?:green|unripe).*plantains?")},
    "potato": {"count": (85919, r"^small/medium-sized potatoes$")},
    "quinoa": {
        "cup": (83924, r"quinoa.*(?:dry|uncooked)|(?:dry|uncooked).*quinoa"),
        "tbsp": (83924, r"quinoa.*(?:dry|uncooked)|(?:dry|uncooked).*quinoa"),
    },
    "sour cream": {
        "cup": (92545, r"(?:low|reduced)[- ]fat sour cream"),
        "tbsp": (92544, r"(?:low|reduced)[- ]fat sour cream"),
    },
    "sweet corn": {"cup": (83030, r"^frozen yellow corn$")},
    "tomato paste": {
        "cup": (86697, r"tomato paste"),
        "tbsp": (86698, r"tomato paste"),
        "tsp": (86698, r"tomato paste"),
    },
    "toasted sesame seed": {
        "cup": (86138, r"toasted sesame seeds?"),
        "tsp": (86138, r"toasted sesame seeds?"),
        "tbsp": (86138, r"toasted sesame seeds?"),
    },
    "wheat germ": {"cup": (83942, r"^wheat germ$")},
    "white pepper": {"tsp": (87566, r"white pepper"), "tbsp": (87567, r"white pepper")},
    "zucchini": {
        "cup": (84608, r"zucchini.*sliced|sliced.*zucchini"),
        "count": (84610, r"^medium zucchinis?$"),
    },
}

# Whole-batch source amounts without an implicit size or yield.
EXACT = {
    ("basedcooking", "danish-pancake", "milk"): ("9 dl milk", "900"),
    ("maff", "maff-en-6189", "japanese flying squid"): ("2杯", "2"),
    ("usda", "icn-home-172089", "egg"): ("1 - Large Egg", "1"),
}
RESTRICTIONS = {
    ("wikibooks", "112827"): (
        ("vegetarian",),
        (),
        "Category:Vegetarian recipes",
        "The original pancake uses dairy, egg and plant ingredients. The unspecified vegetable "
        "oil and almond extract still warrant the original allergen holds.",
    ),
    ("wikibooks", "39237"): (
        ("vegetarian",),
        (),
        "Category:Vegetarian recipes",
        "Original oats, sugar, leavening, cinnamon, salt, milk, butter and eggs support "
        "the source's vegetarian category. Keep dairy, egg and the other original holds.",
    ),
    ("wikibooks", "138212"): (
        ("vegetarian",),
        (),
        "Category:Vegetarian recipes",
        "The original uses vegetable oil and egg. Retain all original allergen holds.",
    ),
    ("wikibooks", "110796"): (
        ("vegetarian",),
        (),
        "Category:Vegetarian recipes",
        "The original lists vegetables, distilled white vinegar, vegetable oil, sugar and "
        "salt. The oil's source is unspecified, so individual allergen holds remain.",
    ),
    ("wikibooks", "108360"): (
        ("vegetarian",),
        (),
        "Category:Vegetarian recipes",
        "The original dressing uses garlic, champagne vinegar, pepper, salt, Dijon mustard "
        "and olive oil. The mustard's gluten uncertainty remains.",
    ),
    ("wikibooks", "457471"): (
        (),
        ("dairy", "egg", "gluten"),
        "2 [[Cookbook:Tablespoon|tablespoons]]",
        "The original sauce uses plain vegetables, spices, salt, water and explicit vegetable "
        "oil. Serving suggestions and optional chile do not change its composition. The oil "
        "could be peanut or soy, and the source makes no positive diet declaration.",
    ),
}
SOURCE_SPANS = {
    (
        "nhlbi",
        "10-2921-page-40",
        "1 Tbsp scallions, minced",
    ): "1 Tbsp fresh scallions (green onions), rinsed and minced",
    (
        "nhlbi",
        "10-2921-page-109",
        "2 cup zucchini, sliced",
    ): "2 C zucchini, rinsed, quartered, and sliced",
}


def load_portions(path):
    if sha256(path.read_bytes()).hexdigest() != INPUTS["source_zip_sha256"]:
        raise ValueError("USDA portion archive differs from the repository's pinned release")
    with ZipFile(path) as archive:
        tables = {}
        for kind in ("food", "food_portion"):
            name = next(n for n in archive.namelist() if Path(n).name == f"{kind}.csv")
            with TextIOWrapper(archive.open(name), encoding="utf-8-sig") as raw:
                key = "fdc_id" if kind == "food" else "id"
                tables[kind] = {row[key]: row for row in csv.DictReader(raw)}
    ids = {str(row_id) for units in PORTIONS.values() for row_id, _ in units.values()}
    return {
        row_id: (row, tables["food"][row["fdc_id"]]["description"])
        for row_id in sorted(ids)
        if (row := tables["food_portion"].get(row_id))
    }


def original_span(data, part):
    raw = data.get("original_source", {})
    text = (
        data.get("original_wikitext")
        or data.get("original_page_text")
        or raw.get("raw_markdown")
        or raw.get("ingredient_source_block")
        or json.dumps(raw.get("ingredients", []), ensure_ascii=False)
    )
    span = part.get("original_line") or part["original"]
    span = SOURCE_SPANS.get((data["source"], data["external_id"], span), span)
    if " ".join(span.split()) in " ".join(text.split()):
        return span
    if data.get("source_document_sha256") and part.get("original_line"):
        return span  # Manually transcribed Harvest of Recipes ingredient line.
    return None


def standard_part(method, factors, url, span, assumption):
    return {
        "method": method,
        "factors": [str(value) for value in factors],
        "source_url": url,
        "source_span": span,
        "assumption": assumption,
    }


def quantity_decision(row, item, part, portions):
    name = item.ingredient.normalized_name
    span = original_span(row.data, part)
    if not span:
        return None
    text = item.source_measure.casefold().strip()
    text = text.translate(str.maketrans(FRACTIONS)).strip()
    manual = EXACT.get((row.source, row.external_id, name))
    if manual and item.source_measure == manual[0]:
        return {"exact": manual[1], "source_span": span}
    if (row.source, row.external_id, name, text) == (
        "usda",
        "harvest-2013-p95",
        "canned apricot",
        "1/4 cup (about 2 ounces) canned apricots, drained and diced",
    ):
        return standard_part(
            "publisher_approximate_weight",
            ["2", "28.349523125", INPUTS["safety_factor"]],
            NIST_MASS,
            span,
            "Publisher's approximate drained batch weight with 15% margin.",
        )
    if re.search(
        r";|\+|\*\s*份数|"
        r"\b(?:about|approximately|extra|substitute|plus|to taste|as needed|or more)\b",
        text,
    ):
        return None
    if row.source == "maff" and item.unit == "ml":
        jp = re.fullmatch(rf"(?:(大さじ|小さじ){AMOUNT}|({NUMBER})カップ)", text)
        if jp:
            spoon, lo, hi, cup = jp.groups()
            factor = {"大さじ": 15, "小さじ": 5, None: 200}[spoon]
            return standard_part(
                "maff_household_volume",
                [max(number(lo or cup), number(hi or lo or cup)), factor],
                MAFF,
                span,
                "Japanese 200 ml kitchen cup or 15/5 ml spoon; upper end of a range.",
            )
    if item.unit == "g" and row.source in {"usda", "nhlbi"}:
        # A publisher's dual amount precedes the same ingredient and gives a total weight.
        mass = re.match(
            rf"^{NUMBER}\s*(?:cups?|tbsps?|tsps?|qt)\.?\s+(?:or\s+|\()"
            rf"(?:(?P<lb>{NUMBER})\s*lbs?\s*)?(?P<oz>{NUMBER})\s*oz\b\)?\s+(?P<tail>.+)$",
            text,
        )
        if mass and not re.search(r"\bor\b|\bfl\b", mass["tail"]):
            ounces = number(mass["oz"]) + (16 * number(mass["lb"]) if mass["lb"] else 0)
            return standard_part(
                "publisher_dual_weight",
                [ounces, "28.349523125"],
                NIST_MASS,
                span,
                "Publisher's batch weight alongside the volume; rounded up to 0.001 g.",
            )
    if re.search(r"\bor\b|\bdivided\b|[/]\s*[a-z]", text):
        return None
    units = "|".join(sorted(VOLUME, key=len, reverse=True))
    match = re.fullmatch(rf"{AMOUNT}\s*(?:(?P<unit>{units})\.?\s+)?(?P<tail>[a-z].*)", text)
    if not match:
        return None
    amount = max(number(match["lo"]), number(match["hi"] or match["lo"]))
    unit, capacity = VOLUME.get(match["unit"], ("count", None))
    tail = match["tail"]
    if item.unit == "ml" and capacity and row.source in {"usda", "nhlbi", "hansik"}:
        if row.source == "hansik" and unit not in {"cup", "tbsp", "tsp"}:
            return None
        if row.source == "hansik" and unit == "cup":
            # Hansik prints direct pairs such as Baekkimchi's 20 cups / 5 L.
            capacity = "250"
        anchor = (
            "https://www.hansik.or.kr/board/re/view/323?menuSn=193&bbsSeq=56946&language=en_US"
            if row.source == "hansik"
            else NIST
        )
        return standard_part(
            "regional_household_volume",
            [amount, capacity, INPUTS["safety_factor"]],
            anchor,
            span,
            f"{capacity} ml per {unit}; upper stated amount plus 15% for household measures.",
        )
    if (
        item.unit != "g"
        or "fat-free" in tail
        or (name in {"coriander leaf", "green onion", "chive"} and "dried" in tail)
    ):
        return None
    donor = PORTIONS.get(name, {}).get(unit)
    if donor and re.search(donor[1], tail):
        portion, description = portions[str(donor[0])]
        scales = {"cup": Decimal(240), "tbsp": Decimal(15), "tsp": Decimal(5)}
        modifier = portion["modifier"]
        donor_unit = modifier.split()[0].replace("tablespoon", "tbsp").rstrip(",")
        scale = scales[unit] / scales[donor_unit] if unit in scales else Decimal(1)
        if unit == "cup" and row.source not in {"usda", "nhlbi"}:
            scale *= Decimal(250) / Decimal(240)
        result = standard_part(
            "usda_household_weight",
            [
                amount,
                Decimal(portion["gram_weight"]) / Decimal(portion["amount"]),
                scale,
                INPUTS["safety_factor"],
            ],
            INPUTS["source_url"],
            span,
            "USDA matched food form; stated upper amount and 15% margin.",
        )
        return result | {
            "fdc_id": portion["fdc_id"],
            "portion_id": portion["id"],
            "food": description,
            "portion_modifier": modifier,
            "portion_amount": portion["amount"],
            "gram_weight": portion["gram_weight"],
            "source_zip_sha256": INPUTS["source_zip_sha256"],
        }
    # Reuse compatible vetted volume/weight conversions on bounded, originally anchored lines.
    if (
        unit in {"tbsp", "tsp"}
        and match["hi"] is None
        and row.source in {"hansik", "nhlbi", "usda"}
    ):
        canonical_text = f"{match['lo']} {unit} {tail}"
        existing = part_for(name, item.unit, {"source_measure": canonical_text})
        if existing and existing["method"] == "usda_household_weight":
            return existing | {"source_span": span}
    return None


def restriction_audit(recipe):
    row = recipe.import_record
    data = row.data
    curation = data["curation"]
    before = {
        "tags": sorted(tag.name for tag in recipe.tags),
        "uncertain_restrictions": sorted(curation["uncertain_restrictions"]),
    }
    assert before["tags"] == sorted(curation["tags"])
    reviewed = RESTRICTIONS.get((row.source, row.external_id))
    after = before
    proof = None
    if reviewed:
        tags, clear, span, conclusion = reviewed
        assert span in data["original_wikitext"]
        assert set(clear) <= set(before["uncertain_restrictions"])
        after = {
            "tags": sorted(set(before["tags"]) | set(tags)),
            "uncertain_restrictions": sorted(set(before["uncertain_restrictions"]) - set(clear)),
        }
        proof = {
            "span": span,
            "source_ingredients": [p["original_line"] for p in data["ingredients"]],
            "conclusion": conclusion,
        }
    blockers = {}
    original_ingredients = []
    for part in data["ingredients"]:
        canonical = part["canonical"]
        span = original_span(data, part)
        original_ingredients.append(
            [canonical, span, part["original"]] if not span else [canonical, span]
        )
        uncertain = set(part.get("uncertain_restrictions", [])) | set(
            CANONICAL.get(canonical, {}).get("uncertain_restrictions", [])
        )
        for key in sorted(uncertain & set(after["uncertain_restrictions"])):
            blockers.setdefault(key, []).append(canonical)
    raw = data.get("original_source", {})
    description = raw.get("description") or []
    if isinstance(description, str):
        description = [description]
    claim_pattern = re.compile(
        r"\b(?:vegan|vegetarian|(?:gluten|dairy|egg|peanut|soy|pork)[- ]free)\b", re.I
    )
    claims = [
        line
        for line in [*data.get("original_wikitext", "").splitlines(), *description]
        if isinstance(line, str) and claim_pattern.search(line)
    ]
    holds = {
        key: (
            "direct contains tag still blocks"
            if f"contains-{key}" in before["tags"]
            else "compound or unspecified component remains"
            if key in blockers
            else "legacy restriction lacks ingredient-level evidence to clear"
        )
        for key in after["uncertain_restrictions"]
    }
    return {
        "before": before,
        "after": after,
        "evidence": proof,
        "holds": holds,
        "blockers": blockers,
        "ingredient_evidence": original_ingredients,
        "source_claims": claims,
    }


def records(frozen, portions):
    decisions, audits = [], []
    for recipe in candidates(frozen):
        row = recipe.import_record
        data = row.data
        identity = {
            "source": row.source,
            "external_id": row.external_id,
            "content_hash": row.content_hash,
            "revision": data.get("revision_id"),
            "revision_url": data.get("revision_url"),
        }
        quantities = {}
        sources = Counter(p["canonical"] for p in data["ingredients"])
        by_name = {p["canonical"]: p for p in data["ingredients"]}
        for item in recipe.ingredients:
            name = item.ingredient.normalized_name
            part = by_name[name]
            if (
                item.quantity is not None
                or usable_quantity_estimate(item)
                or not item.source_measure
                or sources[name] != 1
                or part.get("quantity") is not None
                or part.get("quantity_requires_manual_review")
                or part.get("source_occurrences")
                or part.get("selected_alternatives")
                or part["source_measure"] != item.source_measure
                or part["unit"] != item.unit
            ):
                continue
            choice = quantity_decision(row, item, part, portions)
            if choice:
                quantities[name] = {
                    "source_measure": item.source_measure,
                    "unit": item.unit,
                    **(choice if "exact" in choice else {"parts": [choice]}),
                }
        restriction = None
        if data["curation"]["uncertain_restrictions"]:
            audit = restriction_audit(recipe)
            audits.append(identity | {"name": recipe.name} | audit)
            if audit["before"] != audit["after"]:
                restriction = {k: audit[k] for k in ("before", "after", "evidence")}
        if quantities or restriction:
            decisions.append(
                identity
                | {
                    "recipe_binding": recipe_binding(recipe),
                    "quantities": quantities,
                    **({"restriction": restriction} if restriction else {}),
                }
            )
    return decisions, audits


def write_rows(path, metadata, rows):
    # One recipe per line keeps the generated evidence diff reviewable.
    lines = ",\n".join("    " + json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows)
    header = json.dumps(metadata, ensure_ascii=False, indent=2).removesuffix("\n}")
    path.write_text(header + ',\n  "recipes": [\n' + lines + "\n  ]\n}\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fdc-zip", type=Path, required=True)
    args = parser.parse_args()
    frozen, source_hash = load(SNAPSHOT)
    with localcontext() as context:
        context.prec = 28
        decisions, audits = records(frozen, load_portions(args.fdc_zip))
    metadata = {"policy": POLICY, "snapshot_sha256": source_hash}
    write_rows(MANIFEST, metadata, decisions)
    write_rows(AUDIT, metadata, audits)


if __name__ == "__main__":
    main()
