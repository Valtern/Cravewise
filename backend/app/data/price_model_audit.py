"""Pinned catalog simulation: evidence, quantities, exact costs and budget effects."""

import argparse
import json
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from app.core.modeled_prices import EVIDENCE_PRIORITY
from app.core.pricing import purchase_cost
from app.data.price_model import checksum, load_inputs, modeled_references

CATALOG_PATH = Path(__file__).with_name("price_model_catalog.json")


def audit():
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf8"))
    required = {
        (i["canonical"], i["unit"])
        for r in catalog["recipes"]
        for i in r["ingredients"]
        if not i["optional"]
    }
    defaults = {(r["canonical"], r["unit"]) for r in catalog["ingredients"]}
    pairs = required | defaults
    before = {}
    for ingredient in catalog["ingredients"]:
        for price in [
            ingredient["selected"],
            ingredient["legacy"],
            *ingredient.get("current_evidence", []),
        ]:
            if not price:
                continue
            key = (ingredient["canonical"], price["unit"])
            if (
                key not in before
                or EVIDENCE_PRIORITY[price["evidence"]] > EVIDENCE_PRIORITY[before[key]["evidence"]]
            ):
                before[key] = price
    refs = modeled_references(load_inputs(), pairs)
    after = dict(before)
    for row in refs:
        d = row["data"]
        key = (d["canonical"], d["unit"])
        if (
            key not in after
            or EVIDENCE_PRIORITY[d["evidence_class"]] > EVIDENCE_PRIORITY[after[key]["evidence"]]
        ):
            after[key] = dict(
                quantity=d["reference_quantity"],
                price=d["rounded_price"],
                unit=d["unit"],
                evidence=d["evidence_class"],
                model=d,
            )

    def counts(scope, prices):
        return dict(
            sorted(
                Counter(prices.get(pair, {}).get("evidence", "unpriced") for pair in scope).items()
            )
        )

    def cost(recipe, prices, pantry):
        total = Decimal(0)
        for line in recipe["ingredients"]:
            if line["optional"] or line["canonical"] in pantry:
                continue
            p = prices.get((line["canonical"], line["unit"]))
            if line["quantity"] is None or not p:
                return None
            q, rate, reference = map(Decimal, [line["quantity"], p["price"], p["quantity"]])
            _, whole = purchase_cost(q, rate, reference)
            exact = Fraction(q) * Fraction(rate) / Fraction(reference)
            assert whole == -(-exact.numerator // exact.denominator)
            total += whole
        return int(total)

    recipes = []
    frequency = Counter()
    for recipe in catalog["recipes"]:
        lines = [i for i in recipe["ingredients"] if not i["optional"]]
        frequency.update(i["canonical"] for i in lines)
        pantry = {
            i["canonical"]
            for i in lines
            if i["quantity"] is None or (i["canonical"], i["unit"]) not in before
        }
        row = dict(
            id=recipe["id"],
            name=recipe["name"],
            source_only=sum(i["quantity"] is None for i in lines),
            required_lines=len(lines),
        )
        for name, prices in [("before", before), ("after", after)]:
            scope = {(i["canonical"], i["unit"]) for i in lines}
            row[name] = dict(
                composition=counts(scope, prices),
                empty_pantry_cost=cost(recipe, prices, set()),
                fixed_partial_pantry_cost=cost(recipe, prices, pantry),
            )
        recipes.append(row)
    a = [r["before"]["fixed_partial_pantry_cost"] for r in recipes]
    b = [r["after"]["fixed_partial_pantry_cost"] for r in recipes]
    assert None not in a and None not in b
    differences = [y - x for x, y in zip(a, b, strict=True)]
    # A single realistic pantry profile also permits meaningful ranking comparison.
    common_pantry = {
        "salt",
        "sugar",
        "butter",
        "egg",
        "water",
        "plain flour",
        "black pepper",
        "cooking oil",
        "milk",
        "olive oil",
        "baking powder",
        "brown sugar",
    }
    profile = {}
    for stage, prices in [("before", before), ("after", after)]:
        totals = {r["id"]: cost(r, prices, common_pantry) for r in catalog["recipes"]}
        ranked = sorted(
            [r for r in catalog["recipes"] if totals[r["id"]] is not None],
            key=lambda r: (
                totals[r["id"]],
                sum(
                    not i["optional"] and i["canonical"] not in common_pantry
                    for i in r["ingredients"]
                ),
                r["name"].lower(),
                r["id"],
            ),
        )
        profile[stage] = dict(
            priceable=len(ranked),
            budget_feasible={
                str(budget): sum(v is not None and v <= budget for v in totals.values())
                for budget in [20, 50, 100, 200]
            },
            ranked_ids=[r["id"] for r in ranked],
        )
    old_rank = {id: i for i, id in enumerate(profile["before"]["ranked_ids"])}
    new_rank = {id: i for i, id in enumerate(profile["after"]["ranked_ids"])}
    profile["changed_common_rank_positions"] = sum(
        old_rank[id] != new_rank[id] for id in old_rank.keys() & new_rank.keys()
    )
    profile["available_ingredients"] = sorted(common_pantry)
    nearest = sorted(
        recipes,
        key=lambda r: (
            r["after"]["composition"].get("synthetic", 0),
            r["after"]["composition"].get("unpriced", 0),
            r["source_only"],
            r["name"],
        ),
    )[:15]
    ranks = []
    for stage in ["before", "after"]:
        ranks.append(
            [
                r["id"]
                for r in sorted(
                    recipes,
                    key=lambda r: (r[stage]["fixed_partial_pantry_cost"], r["name"], r["id"]),
                )
            ]
        )
    report = dict(
        policy="price-model-v2.1",
        input_hash=checksum(load_inputs()),
        catalog_hash=checksum(catalog),
        deployment="Offline simulation; no shared database changes",
        canonical_count=len(defaults),
        active_recipes=len(recipes),
        canonical_before=counts(defaults, before),
        canonical_after=counts(defaults, after),
        required_pairs=len(required),
        required_before=counts(required, before),
        required_after=counts(required, after),
        all_pairs=len(pairs),
        all_before=counts(pairs, before),
        all_after=counts(pairs, after),
        modeled_references_produced=len(refs),
        model_examples={
            name: next((r["data"] for r in refs if r["data"]["canonical"] == name), None)
            for name in ["cooking oil", "chicken breast", "egg white", "plain flour"]
        },
        high_frequency=frequency.most_common(20),
        required_source_only=sum(r["source_only"] for r in recipes),
        zero_legacy_recipes={
            stage: sum(r[stage]["composition"].get("synthetic", 0) == 0 for r in recipes)
            for stage in ["before", "after"]
        },
        complete_empty_pantry={
            stage: sum(r[stage]["empty_pantry_cost"] is not None for r in recipes)
            for stage in ["before", "after"]
        },
        cost_changes=dict(
            increased=sum(d > 0 for d in differences),
            decreased=sum(d < 0 for d in differences),
            unchanged=sum(d == 0 for d in differences),
            mean_change=sum(differences) / len(differences),
            min_change=min(differences),
            max_change=max(differences),
            before_mean=sum(a) / len(a),
            after_mean=sum(b) / len(b),
            changed_rank_positions=sum(x != y for x, y in zip(ranks[0], ranks[1], strict=True)),
        ),
        fixed_partial_budget={
            str(budget): dict(before=sum(x <= budget for x in a), after=sum(x <= budget for x in b))
            for budget in [20, 50, 100, 200]
        },
        common_pantry_profile=profile,
        nearest_to_complete=nearest,
        recipes=recipes,
        phase1_readiness=(
            "Pricing is sufficient for controlled Phase 1 experiments using "
            "declared pantry coverage and quantified recipes; full empty-pantry catalog remains "
            "blocked by source-only quantities. Estimates do not guarantee checkout affordability."
        ),
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(audit(), ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
