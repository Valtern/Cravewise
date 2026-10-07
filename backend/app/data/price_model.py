"""Offline Decimal pricing primitives. No HTTP, training or customer-time inference."""

import hashlib
import json
from decimal import Decimal, localcontext
from pathlib import Path
from statistics import median

POLICY = "price-model-v2.1"
INPUTS_PATH = Path(__file__).with_name("price_model_inputs.json")
SAFETY = "1.10"  # Selected by ingredient-disjoint development CV, not the final holdout.


def checksum(value: dict) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def load_inputs() -> dict:
    return json.loads(INPUTS_PATH.read_text(encoding="utf-8"))


def positive(value: str | Decimal) -> Decimal:
    amount = Decimal(value)
    if not amount.is_finite() or amount <= 0 or amount >= Decimal("1000000000"):
        raise ValueError("Model operands must be finite, positive and bounded")
    return amount


def inflation(price: str, old_index: str, new_index: str) -> Decimal:
    with localcontext() as context:
        context.prec = 50
        return positive(price) * positive(new_index) / positive(old_index)


def relative_ratio(pairs: list[dict]) -> Decimal:
    """Median of synchronized, same-currency/unit/form market comparisons."""
    if not pairs:
        raise ValueError("No comparable market pairs")
    keys = set()
    with localcontext() as context:
        context.prec = 50
        ratios = []
        for row in pairs:
            key = (row["market"], row["period"])
            if (
                key in keys
                or row["target_unit"] != row["anchor_unit"]
                or row["target_currency"] != row["anchor_currency"]
            ):
                raise ValueError("Duplicate or incompatible market pair")
            keys.add(key)
            ratios.append(positive(row["target_price"]) / positive(row["anchor_price"]))
        return median(ratios)


def yield_bound(price: str, fraction: str) -> Decimal:
    """Acquisition-equivalent portion bound; no credit for discarded co-products."""
    factor = positive(fraction)
    if factor > 1:
        raise ValueError("Edible yield cannot exceed one")
    with localcontext() as context:
        context.prec = 50
        return positive(price) / factor


def category_estimate(anchors: list[Decimal], safety: str = "1.15") -> Decimal:
    """Same-dimensional reviewed family donors, upper median plus explicit margin."""
    if not anchors:
        raise ValueError("Unseen family has no grounded donors; retain legacy fallback")
    with localcontext() as context:
        context.prec = 50
        return sorted(positive(a) for a in anchors)[len(anchors) // 2] * positive(safety)


def reference_cents(value: Decimal) -> Decimal:
    """Ceil exactly once at the database's two-decimal reference boundary."""
    with localcontext() as context:
        context.prec = 50
        cents, remainder = divmod(positive(value) * 100, Decimal(1))
        return (cents + bool(remainder)) / 100


def modeled_references(inputs: dict, pairs: set[tuple[str, str]]) -> list[dict]:
    """Build versioned references offline. Unsupported forms/dimensions stay fallback.

    Input facts never change. Direct selection stays ahead of these references at runtime.
    Single web examples inform a model; they are not promoted into observed evidence.
    """
    if inputs.get("schema") != "price-model-v2-inputs-v1":
        raise ValueError("Unknown model inputs")
    result = []
    input_hash = checksum(inputs)
    donors = inputs["anchors"] + inputs["seeds"]
    donors = [{k: v for k, v in r.items() if k != "provenance"} for r in donors]
    seed_ids = {r["id"]: r for r in inputs["seeds"]}
    if len(seed_ids) != len(inputs["seeds"]):
        raise ValueError("Duplicate model seed")
    for canonical, unit in sorted(pairs):
        family = inputs["families"].get(canonical, "unassigned")
        support = [r for r in donors if r["family"] == family and r["unit"] == unit]
        # These families mix incompatible forms without target-specific support.
        if family in {"unassigned", "fish", "processed_fish", "pulses", "duck", "dairy_solid"}:
            support = []
        if family == "dry_seasoning" and canonical not in {
            "black pepper",
            "white pepper",
            "piper pepper",
        }:
            support = []
        if family == "poultry" and canonical not in {
            "chicken breast",
            "chicken drumstick",
            "chicken wingette",
        }:
            support = []
        method, evidence = "family_upper_median", "category_estimate"
        with localcontext() as context:
            context.prec = 50
            rates = [
                inflation(r["price"], r["old_index"], r["new_index"])
                * 100
                / positive(r["quantity"])
                if r.get("old_index")
                else positive(r["price"]) * 100 / positive(r["quantity"])
                for r in support
            ]
            detail = {
                "family": family,
                "donors": support,
                "normalized_donor_rates": list(map(str, rates)),
            }
            historical = [
                r for r in support if r.get("old_index") and r.get("canonical") == canonical
            ]
            if historical:
                support = historical
                rates = [
                    inflation(r["price"], r["old_index"], r["new_index"])
                    * 100
                    / positive(r["quantity"])
                    for r in support
                ]
                detail = {
                    "family": family,
                    "donors": support,
                    "normalized_donor_rates": list(map(str, rates)),
                    "inflation_series": inputs["inflation"],
                }
                method, evidence = "historical_food_cpi", "modeled"
            if canonical == "chicken breast" and unit == "g":
                whole = seed_ids[inputs["ratios"]["anchor_id"]]
                ratio = relative_ratio(inputs["ratios"]["pairs"])
                rates = [positive(whole["price"]) * 100 / positive(whole["quantity"]) * ratio]
                detail = {
                    "anchor": whole,
                    "relative_ratio": str(ratio),
                    "comparison": inputs["ratios"],
                }
                method, evidence = "cross_market_ratio", "modeled"
            if canonical in {"egg white", "egg yolk"} and unit == "g":
                egg = next((r for r in inputs["anchors"] if r["canonical"] == "egg"), None)
                # The default egg anchor is count-based; freeze its separate mass evidence.
                egg = egg or inputs.get("egg_mass_anchor")
                if egg:
                    fraction = inputs["yields"]["white" if canonical == "egg white" else "yolk"]
                    rates = [
                        yield_bound(
                            str(positive(egg["price"]) * 100 / positive(egg["quantity"])), fraction
                        )
                    ]
                    detail = {
                        "anchor": egg,
                        "yield_fraction": fraction,
                        "yield_source": inputs["yields"],
                    }
                    method, evidence = "yield_acquisition_equivalent", "modeled"
            if not rates:
                continue
            exact = category_estimate(rates, SAFETY)
            data = dict(
                policy=POLICY,
                input_hash=input_hash,
                canonical=canonical,
                unit=unit,
                reference_quantity="100",
                rounded_price=str(reference_cents(exact)),
                modeled_on=inputs["as_of"],
                valid_days=90,
                method=method,
                evidence_class=evidence,
                confidence="low",
                safety_factor=SAFETY,
                exact_reference_price=str(exact),
                formula="upper_median(normalized_rates) * safety_factor; ceiling to cents",
                operands=detail,
            )
            result.append({"fingerprint": checksum(data), "data": data})
    return result
