"""Offline, reviewable conversions using pinned USDA SR household portions.

Bounded seasoning allowances are economic assumptions; unbounded amounts stay unknown.
This estimates portions, not purchased packs or a guaranteed checkout receipt.
"""

import json
import re
from decimal import ROUND_CEILING, Decimal, localcontext
from fractions import Fraction
from functools import reduce
from pathlib import Path

from app.core.quantity_estimates import POLICY, binding, checksum

INPUTS = json.loads(Path(__file__).with_name("household_portions.json").read_text(encoding="utf-8"))
SEASONINGS = json.loads(
    Path(__file__).with_name("seasoning_allowances.json").read_text(encoding="utf-8")
)
INPUT_HASH = checksum({"portions": INPUTS, "seasonings": SEASONINGS})
FRACTIONS = {
    "¼": " 1/4",
    "½": " 1/2",
    "¾": " 3/4",
    "⅓": " 1/3",
    "⅔": " 2/3",
    "⅛": " 1/8",
    "⅜": " 3/8",
    "⅝": " 5/8",
    "⅞": " 7/8",
}
NUMBER = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"
CAPACITY_SOURCE = "https://en.wikibooks.org/wiki/Cookbook:Units_of_measurement"


def number(text: str) -> Decimal:
    value = sum((Fraction(s) for s in text.split()), Fraction())
    return Decimal(value.numerator) / Decimal(value.denominator)


def measure(text: str) -> tuple[Decimal, str, str] | None:
    text = text.lower().strip()
    for symbol, replacement in FRACTIONS.items():
        text = text.replace(symbol, replacement)
    text = re.sub(r"^[a-z ]{1,24}:\s*", "", text.replace("'''", "")).strip()
    text = re.sub(r"^(?:a |one )?(pinch|dash)\b", r"1 \1", text)
    match = re.match(rf"^({NUMBER})(?:\s*(?:–|—|-|to)\s*({NUMBER}))?\s*(.*)$", text)
    if not match:
        return None
    amount = max(number(match[1]), number(match[2])) if match[2] else number(match[1])
    tail = match[3]
    if amount <= 0:
        return None
    for unit, pattern in [
        ("kg", r"^(?:kg|kilograms?)\b"),
        ("g", r"^(?:g|grams?)\b"),
        ("oz", r"^(?:oz|ounces?)\b"),
        ("lb", r"^(?:lb|lbs|pounds?)\b"),
        ("ml", r"^(?:ml|millilitres?|milliliters?)\b"),
        ("l", r"^(?:l|litres?|liters?)\b"),
        ("cup", r"^(?:(?:us|metric)\s+)?cups?\b"),
        ("tbsp", r"^(?:tablespoons?|tbsp\.?)\b"),
        ("tsp", r"^(?:teaspoons?|tsp\.?)\b"),
        ("clove", r"^cloves?\b"),
        ("stick", r"^sticks?\b"),
        ("slice", r"^slices?\b"),
        ("stalk", r"^(?:stalks?|ribs?)\b"),
        ("dash", r"^(?:pinch(?:es)?|dash(?:es)?)\b"),
    ]:
        if re.match(pattern, tail):
            return amount, unit, tail
    return amount, "count", tail


def portion(ingredient: str, unit: str, text: str) -> dict | None:
    food = INPUTS["foods"].get(ingredient)
    if not food:
        return None
    if "fresh" in text and "dried" in food["description"].lower():
        return None
    # Hard Parmesan volume is not grated Parmesan; fresh/dried herbs stay distinct.
    if ingredient == "parmesan cheese" and unit in {"cup", "tbsp", "tsp"} and "grated" not in text:
        return None
    candidates = []
    for row in food["portions"]:
        modifier = row["modifier"].lower()
        if "melted" in modifier and "melted" not in text:
            continue
        if ingredient in {"pasta", "cooked pasta"}:
            shape = (
                "elbows"
                if "macaroni" in text
                else next(
                    (s for s in ("rotini", "penne", "spaghetti", "shells") if s in text), None
                )
            )
            if shape and shape not in modifier:
                continue
        if unit == "count":
            if not re.search(r"\b(?:small|medium|large|fruit|cucumber)\b", modifier):
                continue
            # Only named produce, not guessed weights for meat cuts or packages.
            if ingredient not in {
                "onion",
                "carrot",
                "potato",
                "tomato",
                "apple",
                "lemon",
                "banana",
                "bell pepper",
                "cucumber",
                "egg white",
                "egg yolk",
                "turnip",
            }:
                continue
            size = next((s for s in ("small", "medium", "large") if s in text), None)
            if size and size not in modifier:
                continue
            if any(s in modifier for s in ("slice", "strip", "cherry", "plum", "nlea")):
                continue
        elif not re.match(rf"^{unit}\b", modifier):
            continue
        if (
            ingredient == "black pepper"
            and "whole" in modifier
            and not any(s in text for s in ("whole", "peppercorn"))
        ):
            continue
        if ingredient == "piper pepper" and "ground" in modifier and "ground" not in text:
            continue
        if "packed" in modifier and "unpacked" in text and "unpacked" not in modifier:
            continue
        if "chopped" in text and "sliced" in modifier:
            continue
        if "grated" in text and "chopped" in modifier:
            continue
        candidates.append(row)
    # When author omits size/packing, select the larger published compatible
    # household portion, explicitly as an approximation, never an observation.
    return max(
        candidates, key=lambda r: Decimal(r["gram_weight"]) / Decimal(r["amount"]), default=None
    )


def part_for(name: str, target: str, source: dict) -> dict | None:
    q = source.get("quantity")
    if q is not None and source["unit"] == target:
        return {
            "method": "authored_normalized",
            "factors": [str(q)],
            "source_measure": source.get("source_measure"),
        }
    text = source.get("source_measure") or source.get("original", "")
    # A parenthetical package mass denotes the author's TOTAL amount (e.g.
    # 2 cans, about 30 oz), not the mass of each can. No package size invented.
    package = re.match(
        rf"^({NUMBER})\s+(?:cans?|packages?)\s*\(\s*(about\s+)?({NUMBER})\s+(ounces?|oz|pounds?|lb|grams?|g)\s*\)",
        text.lower().translate(str.maketrans(FRACTIONS)).strip(),
    )
    if package and target == "g":
        mass = number(package[3])
        factor = (
            "28.349523125"
            if package[4] in {"ounce", "ounces", "oz"}
            else ("453.59237" if package[4] in {"pound", "pounds", "lb"} else "1")
        )
        return {
            "method": "authored_package_total_mass",
            "factors": [str(mass), factor, INPUTS["safety_factor"] if package[2] else "1"],
            "source_measure": text,
            "source_url": "https://www.nist.gov/pml/owm/si-units-mass",
            "assumption": (
                "Author-stated total net mass; no credit for drained liquid. "
                "About amounts receive 15% margin."
            ),
        }
    parsed = measure(text)
    count_names = {
        "onion",
        "carrot",
        "potato",
        "tomato",
        "apple",
        "lemon",
        "banana",
        "bell pepper",
        "cucumber",
        "egg white",
        "egg yolk",
    }
    if q is not None and source["unit"] == "piece" and name in count_names:
        parsed = Decimal(q), "count", parsed[2] if parsed and parsed[1] == "count" else name
    if not parsed:
        return None
    amount, unit, tail = parsed
    if name == "celery" and unit == "count" and re.search(r"\b(?:stalks?|ribs?)\b", tail):
        unit = "stalk"
    safety = INPUTS["safety_factor"]
    if (target == "g" and unit in {"g", "kg", "oz", "lb"}) or (
        target == "ml" and unit in {"ml", "l"}
    ):
        factor = {
            "g": "1",
            "kg": "1000",
            "oz": "28.349523125",
            "lb": "453.59237",
            "ml": "1",
            "l": "1000",
        }[unit]
        return {
            "method": "standard_measure",
            "factors": [str(amount), factor],
            "source_url": "https://www.nist.gov/pml/owm/si-units-mass",
            "source_measure": text,
        }
    if unit == "count":
        forms = {
            "potato": "potatoes",
            "tomato": "tomatoes",
            "apple": "apples",
            "onion": "onions",
            "carrot": "carrots",
            "lemon": "lemons",
            "banana": "bananas",
            "bell pepper": "bell peppers",
            "cucumber": "cucumbers",
            "egg white": "egg whites",
            "egg yolk": "egg yolks",
            "turnip": "turnips",
        }
        if name in forms and not re.match(
            rf"^(?:(?:small|medium|large|whole)\s+)?(?:{name}|{forms[name]})\b", tail
        ):
            return None
    if target == "ml" and unit in {"cup", "tbsp", "tsp"}:
        # Use the larger 250 ml household cup conservatively, including US
        # recipes. This is an explicit policy, not an authored volume.
        capacity = {"cup": "250", "tbsp": "15", "tsp": "5"}[unit]
        return {
            "method": "household_volume",
            "factors": [str(amount), capacity, safety],
            "source_url": CAPACITY_SOURCE,
            "source_measure": text,
        }
    if (
        target == "piece"
        and unit == "count"
        and re.match(r"^(?:(?:large|medium|small|whole)\s+)?eggs?\b", tail)
    ):
        return {"method": "authored_count", "factors": [str(amount)], "source_measure": text}
    if target != "g":
        return None
    if unit == "dash" and name in {"salt", "black pepper", "piper pepper"}:
        food = INPUTS["foods"][name]
        row = next(r for r in food["portions"] if r["modifier"] == "dash")
        return {
            "method": "pinch_dash_proxy",
            "factors": [str(amount), row["gram_weight"], safety],
            "source_url": INPUTS["source_url"],
            "fdc_id": food["fdc_id"],
            "portion_id": row["id"],
            "source_measure": text,
            "assumption": "A pinch uses the published dash weight; household pinches vary.",
        }
    row = portion(name, unit, tail)
    scale = Decimal(1)
    if unit == "dash" and row is None:
        row = portion(name, "tsp", tail)
        scale = Decimal("0.125")
    if row is None and unit in {"cup", "tbsp", "tsp"}:
        for donor_unit in ("cup", "tbsp", "tsp"):
            row = portion(name, donor_unit, tail)
            if row:
                volumes = {"cup": Decimal(240), "tbsp": Decimal(15), "tsp": Decimal(5)}
                scale = volumes[unit] / volumes[donor_unit]
                break
    if row is None:
        return None
    if unit == "cup":
        scale *= Decimal(250) / Decimal(240)
    food = INPUTS["foods"][name]
    return {
        "method": "usda_household_weight",
        "factors": [
            str(amount),
            str(Decimal(row["gram_weight"]) / Decimal(row["amount"])),
            str(scale),
            safety,
        ],
        "source_url": INPUTS["source_url"],
        "source_zip_sha256": INPUTS["source_zip_sha256"],
        "fdc_id": food["fdc_id"],
        "food": food["description"],
        "portion_id": row["id"],
        "portion_modifier": row["modifier"],
        "source_measure": text,
        "assumption": "Pinch/dash proxy uses one eighth teaspoon."
        if unit == "dash"
        else "Larger compatible published household portion; 15% margin.",
    }


def build_quantity_estimate(item) -> dict | None:
    row = item.recipe.import_record
    if not row:
        return None
    name = item.ingredient.normalized_name
    sources = [s for s in row.data["ingredients"] if s["canonical"] == name]
    if not sources or any(s.get("quantity_requires_manual_review") for s in sources):
        return None
    # Try a priced standard dimension; never reinterpret the authored quantity.
    target = "ml" if item.unit == "ml" else "piece" if name == "egg" else "g"
    with localcontext() as context:
        context.prec = 50
        parts = []
        for source in sources:
            part = part_for(name, target, source)
            if part is None and name in {"salt", "black pepper", "piper pepper"}:
                text = source.get("source_measure") or source.get("original", "")
                text = (
                    text.lower()
                    .replace("freshly-ground", "ground")
                    .replace("freshly ground", "ground")
                )
                ordinary = re.fullmatch(
                    r"(?:ground |coarse |kosher )?(?:salt|black pepper|pepper)"
                    r"(?:,? (?:to taste|\(as desired\)))?"
                    r"(?: \(from authored salt and pepper line\))?",
                    text.strip(),
                )
                # Preservation/brining needs recipe-specific salinity; no generic
                # seasoning allowance. This is an economic assumption, not a dose
                # that replaces the author's cooking instruction.
                preserving = re.search(
                    r"brin[ei]|curing|ferment|preserv|pickle|sauerkraut",
                    item.recipe.name + " " + item.recipe.instructions,
                    re.I,
                )
                if ordinary and not preserving and source.get("quantity") is None:
                    donor = "salt" if name == "salt" else "black pepper"
                    allowance = SEASONINGS["allowances"][donor]
                    factors = (
                        [allowance["grams_per_serving"], str(item.recipe.servings)]
                        if item.recipe.servings
                        else [allowance["batch_grams"]]
                    )
                    part = {
                        "method": "seasoning_allowance",
                        "factors": [*factors, INPUTS["safety_factor"]],
                        "source_url": SEASONINGS["source_url"],
                        "source_sha256": SEASONINGS["source_sha256"],
                        "source_measure": source.get("source_measure"),
                        "assumption": SEASONINGS["policy"],
                        "donor_count": allowance["donor_count"],
                        "yield_known": item.recipe.servings is not None,
                    }
            parts.append(part)
        if any(p is None for p in parts):
            return None
        if all(p["method"] == "authored_normalized" for p in parts):
            return None
        quantity = sum(
            (reduce(lambda a, b: a * Decimal(b), p["factors"], Decimal(1)) for p in parts),
            Decimal(0),
        )
        body = {
            "policy": POLICY,
            "input_hash": INPUT_HASH,
            "binding": binding(item),
            "unit": target,
            "quantity": str(quantity.quantize(Decimal(".001"), rounding=ROUND_CEILING)),
            "unrounded_quantity": str(quantity),
            "quantity_rounding": "ceiling-0.001-v1",
            "parts": parts,
            "assumptions": [
                "Published household portions are proxies, not measured recipe quantities.",
                "Larger compatible portion when size/packing is unspecified; 15% quantity margin.",
                "Unspecified cups use 250 ml; spoons use 15/5 ml. Unknown amounts remain unknown.",
            ],
        }
        return body | {"checksum": checksum(body)}
