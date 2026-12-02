"""Independent plain-data reference: no imports from application code.

Rational arithmetic avoids the production Decimal/divmod implementation. Source
factor products allow 1e-40 serialization error from the documented 50-digit
quantity construction, never a monetary rounding tolerance.
"""

import hashlib
import json
import math
import re
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction as F

LEVELS = {
    "direct_official": 5,
    "standard_unit": 4,
    "edible_yield": 3,
    "modeled": 2,
    "category_estimate": 1,
    "synthetic": 0,
}
FOODS = {"pork", "beef", "chicken", "seafood", "dairy", "egg", "peanut", "soy", "gluten"}
ANIMALS = {"contains-" + x for x in ("pork", "beef", "chicken", "seafood")}
UNITS = {"g", "ml", "piece"}


def digest(value, *, unicode=False):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=not unicode).encode()
    ).hexdigest()


def kind(row):
    imported = row["import"]
    if not imported:
        return "main"
    quality = imported["data"].get("quality_review", {})
    if (
        quality.get("policy") == "recipe-quality-v1"
        and quality.get("content_hash") == imported["content_hash"]
    ):
        return quality.get("category", "unreviewed")
    return "unreviewed"


def safety(row, scenario, names=()):
    tags = {t["name"] for t in row["tags"]}
    restrictions = set(scenario.get("restrictions", []))
    exclusions = set(scenario.get("excluded_ingredients", []))
    source = row["import"] or {}
    data = source.get("data", {})
    uncertain = set(data.get("curation", {}).get("uncertain_restrictions", []))
    correction = data.get("phase1_safety")
    if correction and correction["content_hash"] == source["content_hash"]:
        uncertain.update(correction.get("uncertain_restrictions", []))
    if "cooking oil" in names:
        if "peanut oil" in exclusions and "peanut" in uncertain:
            return False
        if {"soy oil", "soybean oil"} & exclusions and "soy" in uncertain:
            return False
        if "vegetable oil" in exclusions:
            return False
    blocked = {"contains-" + x for x in (restrictions | exclusions) & FOODS}
    if restrictions & {"vegan", "vegetarian"}:
        diet = "vegan" if "vegan" in restrictions else "vegetarian"
        if diet not in tags:
            return False
        blocked |= ANIMALS
    if "vegan" in restrictions:
        blocked |= {"contains-dairy", "contains-egg"}
    return not (tags & blocked or uncertain & (restrictions | exclusions))


class Oracle:
    def __init__(self, data, *, evidence_floor=0, quantities=True):
        self.data = data
        self.ingredients = {r["ingredient"]["id"]: r for r in data["ingredients"]}
        self.today = (datetime.fromisoformat(data["captured_at"]) + timedelta(hours=8)).date()
        self.floor, self.quantities = evidence_floor, quantities

    def name(self, line):
        return self.ingredients[line["ingredient_id"]]["ingredient"]["normalized_name"]

    def price(self, line, unit):
        usable = []
        for entry in self.ingredients[line["ingredient_id"]]["prices"]:
            p, daily, observation = entry["price"], entry["daily"], entry["observation"]
            if (
                p["currency"] != "TWD"
                or p["unit"] != unit
                or F(p["quantity"]) <= 0
                or F(p["estimated_price"]) < 0
                or daily
                and not daily["is_current"]
            ):
                continue
            origin = daily or observation
            evidence = "direct_official" if origin else "synthetic"
            if daily and daily["source"] == "price-model-v2":
                m = daily["data"]
                evidence = m.get("evidence_class")
                if not (
                    m.get("policy") == "price-model-v2.1"
                    and evidence in {"modeled", "category_estimate"}
                    and m.get("method")
                    in {
                        "family_upper_median",
                        "historical_food_cpi",
                        "cross_market_ratio",
                        "yield_acquisition_equivalent",
                    }
                    and m.get("confidence") == "low"
                    and m.get("valid_days") == 90
                    and 0
                    <= (self.today - datetime.fromisoformat(m["modeled_on"]).date()).days
                    <= 90
                    and len(m.get("input_hash", "")) == 64
                    and m.get("unit") == unit
                    and m.get("canonical") == self.name(line)
                    and F(m["reference_quantity"]) == F(p["quantity"])
                    and F(m["rounded_price"]) == F(p["estimated_price"])
                    and F(m["exact_reference_price"]) > 0
                    and digest(m, unicode=True) == daily["fingerprint"]
                ):
                    continue
            elif origin:
                age = (self.today - datetime.fromisoformat(p["observed_at"]).date()).days
                if not 0 <= age <= 30:
                    continue
                if daily and daily["data"].get("conversion"):
                    evidence = daily["data"]["conversion"]["evidence_class"]
            if LEVELS.get(evidence, -1) < self.floor:
                continue
            key = (
                LEVELS[evidence],
                {"retail": 2, "wholesale": 1}.get((origin or {}).get("kind"), 0),
                p["observed_at"],
                (origin or {}).get("fingerprint") or str(p["id"]),
            )
            usable.append((key, p, evidence))
        return max(usable, key=lambda x: x[0])[1:] if usable else None

    def quantity(self, row, line):
        if not self.quantities or not row["import"]:
            return None
        imported, recipe = row["import"], row["recipe"]
        q = imported["data"].get("quantity_estimates", {}).get(self.name(line))
        if not isinstance(q, dict):
            return None
        binding = {
            "source_hash": imported["content_hash"],
            "ingredient": self.name(line),
            "quantity": str(Decimal(line["quantity"]).normalize())
            if line["quantity"] is not None
            else None,
            "unit": line["unit"],
            "source_measure": line["source_measure"],
            "servings": recipe["servings"],
            "recipe_hash": digest({"name": recipe["name"], "instructions": recipe["instructions"]}),
        }
        try:
            total = sum((math.prod(F(v) for v in part["factors"]) for part in q["parts"]), F(0))
            if (
                q["policy"] == "household-portions-v1"
                and re.fullmatch("[0-9a-f]{64}", q["input_hash"])
                and digest({k: v for k, v in q.items() if k != "checksum"}) == q["checksum"]
                and q["binding"] == binding
                and q["unit"] in UNITS
                and q["parts"]
                and all(
                    part["factors"] and all(F(v) > 0 for v in part["factors"])
                    for part in q["parts"]
                )
                and abs(total - F(q["unrounded_quantity"])) <= F(1, 10**40)
                and q["quantity_rounding"] == "ceiling-0.001-v1"
                and F(q["quantity"]) == F(math.ceil(F(q["unrounded_quantity"]) * 1000), 1000)
                and 0 < F(q["quantity"]) < 10**9
                and q["assumptions"]
            ):
                return F(q["quantity"]), q["unit"]
        except (KeyError, ValueError, TypeError, ZeroDivisionError):
            pass
        return None

    def evaluate(self, row, s):
        scope, category = s.get("recipe_scope", "meals"), kind(row)
        if (
            not row["recipe"]["is_active"]
            or category == "incomplete"
            or scope == "meals"
            and category not in {"main", "breakfast"}
            or scope not in {"meals", "all"}
            and category != scope
        ):
            return None, "scope"
        if (
            not row["lines"]
            or not safety(row, s, {self.name(line) for line in row["lines"]})
            or any(
                self.name(line).lower() in s.get("excluded_ingredients", [])
                for line in row["lines"]
            )
        ):
            return None, "safety"
        required = [line for line in row["lines"] if not line["is_optional"]]
        pantry = set(s.get("available_ingredients", []))
        covered = sum(self.name(line).lower() in pantry for line in required)
        if s.get("cook_now", False) and covered != len(required):
            return None, "cook_now"
        total, complete, costs = 0, True, {}
        for line in sorted(required, key=self.name):
            name, quantity, unit = self.name(line), line["quantity"], line["unit"]
            # Selected identity needs no purchase, regardless of missing amount.
            if name.lower() in pantry:
                continue
            amount = F(quantity) if quantity is not None else None
            price = self.price(line, unit) if amount is not None and unit in UNITS else None
            if amount is not None and amount <= 0:
                return None, "invalid_quantity"
            if amount is None or price is None:
                estimate = self.quantity(row, line)
                if estimate:
                    amount, unit = estimate
                    price = self.price(line, unit)
            zero_water = (
                self.price(line, line["unit"]) if name == "water" and amount is None else None
            )
            if zero_water and F(zero_water[0]["estimated_price"]) == 0:
                cost = 0
            elif amount is None or unit not in UNITS or price is None:
                if s["budget"] is not None:
                    return None, "quantity" if amount is None else "unpriced"
                cost, complete = None, False
            else:
                p, _ = price
                cost = math.ceil(amount * F(p["estimated_price"]) / F(p["quantity"]))
            costs[name] = cost
            total += cost or 0
        if s["budget"] is not None and total > F(str(s["budget"])):
            return None, "budget"
        return {
            "id": row["recipe"]["id"],
            "name": row["recipe"]["name"],
            "cost": total if complete else None,
            "covered": covered,
            "required": len(required),
            "lines": costs,
        }, None

    def run(self, scenario):
        results, blockers = [], {}
        for row in self.data["recipes"]:
            result, reason = self.evaluate(row, scenario)
            if result:
                results.append(result)
            else:
                blockers[reason] = blockers.get(reason, 0) + 1
        results.sort(
            key=lambda r: (
                -F(r["covered"], max(1, r["required"])),
                -r["covered"],
                r["cost"] if scenario["budget"] is not None else 0,
                r["required"] - r["covered"],
                " ".join(r["name"].lower().split()),
                r["id"],
            )
        )
        return results, blockers
