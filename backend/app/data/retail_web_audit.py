"""Offline, research-only retail snapshot replay; never fetches or writes prices.

Product compatibility is separate from permission to activate evidence. Preview
references are hypothetical and must not be imported by operational price sync.
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from types import SimpleNamespace

from app.core.pricing import purchase_cost

SNAPSHOT = Path(__file__).with_name("retail_web_research.json")
UNITS = {
    "g": ("g", Decimal(1)),
    "kg": ("g", Decimal(1000)),
    "ml": ("ml", Decimal(1)),
    "L": ("ml", Decimal(1000)),
}


def fingerprint(value: dict) -> str:
    """Hash extracted facts, not a retailer response or proof of authenticity."""
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def normalize(row: dict) -> tuple[str, Decimal, Decimal]:
    """Preserve package operands; accept only explicit mass or volume units."""
    unit, factor = UNITS[row["package_unit"]]
    # Strings prevent binary float evidence from entering Decimal arithmetic.
    if not all(isinstance(row[k], str) for k in ("package_quantity", "regular_price")):
        raise ValueError("Package and price evidence must be decimal strings")
    quantity = Decimal(row["package_quantity"])
    regular = Decimal(row["regular_price"])
    if (
        row["currency"] != "TWD"
        or not quantity.is_finite()
        or not regular.is_finite()
        or not 0 < quantity < Decimal("1e9")
        or not 0 < regular < Decimal("1e9")
    ):
        raise ValueError("Invalid package or regular price")
    with localcontext() as context:
        context.prec = 50
        return unit, quantity * factor, regular


def replay(snapshot: dict, *, as_of: date, max_age_days: int = 90) -> dict:
    """Validate facts, quarantine rights, and derive ordinary-product previews.

    Upper median selects an actual SKU's exact package operands. All records and
    previews remain research-only, including those with compatible identities.
    A 90-day horizon is a sensitivity assumption, not calibrated price stability.
    """
    if snapshot["schema"] != "retail-web-research-v1" or max_age_days < 0:
        raise ValueError("Unsupported research schema or age horizon")
    seen = set()
    groups = defaultdict(list)
    rows = []
    sources = {source["id"]: source for source in snapshot["sources"]}
    for row in sorted(snapshot["products"], key=lambda item: item["id"]):
        if row["id"] in seen:
            raise ValueError("Duplicate product ID")
        seen.add(row["id"])
        reasons = []
        source = sources[row["source"]]
        if source["activation_review"] != "approved":
            reasons.append("source_reuse_unresolved_or_restricted")
        if source["id"] != "cfbs":
            reasons.append("outside_manual_research_preview_scope")
        if row["identity_review"] != "compatible":
            reasons.append("identity_" + row["identity_review"])
        if row["population"] != "ordinary":
            reasons.append("nonordinary_population")
        if row["public_purchase_link"] is not True:
            reasons.append("availability_unresolved")
        if row["evidence_type"] != "first_party_product_page":
            reasons.append("discovery_only")
        try:
            observed = date.fromisoformat(row["retrieved_on"])
            if not 0 <= (as_of - observed).days <= max_age_days:
                reasons.append("outside_research_age_horizon")
            unit, quantity, regular = normalize(row)
        except (KeyError, ValueError, TypeError, InvalidOperation):
            reasons.append("package_or_regular_price_unresolved")
            unit, quantity, regular = None, None, None
        result = {
            "id": row["id"],
            "facts_sha256": fingerprint(row),
            "activation_ready": False,
            "quarantine_reasons": reasons,
            "normalized_unit": unit,
            "normalized_package_quantity": str(quantity) if quantity else None,
            "regular_price": str(regular) if regular else None,
        }
        rows.append(result)
        # Permission is deliberately ignored ONLY for the labelled what-if.
        # It can never produce operational references or shared database writes.
        if not [reason for reason in reasons if reason != "source_reuse_unresolved_or_restricted"]:
            with localcontext() as context:
                context.prec = 50
                groups[(row["canonical"], unit)].append(
                    (regular / quantity, row["id"], regular, quantity)
                )
    previews = []
    for (canonical, unit), observations in sorted(groups.items()):
        observations.sort()
        _, selected, regular, quantity = observations[len(observations) // 2]
        previews.append(
            {
                "canonical": canonical,
                "unit": unit,
                "selected_product": selected,
                "supporting_products": sorted(item[1] for item in observations),
                "package_quantity": str(quantity),
                "regular_price": str(regular),
                "research_only": True,
            }
        )
    return {
        "schema": "retail-web-research-replay-v1",
        "as_of": as_of.isoformat(),
        "max_age_days": max_age_days,
        "snapshot_sha256": fingerprint(snapshot),
        "activation_ready": False,
        "operational_references": [],
        "derivation": "upper-median-ordinary-regular-package-v1",
        "records": rows,
        "hypothetical_references": previews,
    }


def catalog_impact(session, previews: list[dict], *, now: datetime) -> dict:
    """Compare actual coverage with a rights-IGNORING, in-memory what-if.

    Caller enforces read-only development access. No ORM objects are mutated.
    Existing real evidence always wins; only synthetic/unpriced pairs can change.
    """
    from sqlalchemy import select

    from app.data.ingestion.mappings import CANONICAL
    from app.data.price_sync import pricing_coverage
    from app.models import Ingredient
    from app.repositories.recipes import list_recipe_candidates
    from app.services.recommendations import price_evidence, reference_price

    candidate = {(r["canonical"], r["unit"]): r for r in previews}
    recipes = list_recipe_candidates(session)
    ingredients = list(session.scalars(select(Ingredient)))

    def operands(item, hypothetical=False):
        price = reference_price(item, "TWD", now=now)
        row = candidate.get((item.ingredient.normalized_name, item.unit))
        if hypothetical and row and (price is None or price_evidence(price) == "synthetic"):
            return Decimal(row["regular_price"]), Decimal(row["package_quantity"]), True
        return (price.estimated_price, price.quantity, False) if price else None

    pairs = {
        (item.ingredient.normalized_name, item.unit): item
        for recipe in recipes
        for item in recipe.ingredients
        if not item.is_optional
    }
    defaults = {
        (i.normalized_name, CANONICAL[i.normalized_name]["unit"]): SimpleNamespace(
            ingredient=i, unit=CANONICAL[i.normalized_name]["unit"]
        )
        for i in ingredients
        if i.normalized_name in CANONICAL
    }

    def coverage(items):
        before, after = Counter(), Counter()
        for item in items.values():
            price = reference_price(item, "TWD", now=now)
            kind = price_evidence(price) if price else "unpriced"
            if kind == "direct_official":
                kind = "direct_" + (price.daily_reference or price.observation).kind
            before[kind] += 1
            selected = operands(item, True)
            after["hypothetical_retail_web" if selected and selected[2] else kind] += 1
        return {"actual": dict(sorted(before.items())), "hypothetical": dict(sorted(after.items()))}

    budget_rows = []
    costs = []
    changed = []
    for recipe in recipes:
        required = [i for i in recipe.ingredients if not i.is_optional]
        # Same partial pantry in both scenarios; covers source-only or still
        # unpriced dimensions. Empty-pantry feasibility is counted separately.
        pantry = {
            i.ingredient.normalized_name
            for i in required
            if i.quantity is None or operands(i) is None
        }
        # A newly priced dimension must stay missing to measure its true impact.
        pantry -= {
            i.ingredient.normalized_name
            for i in required
            if i.quantity is not None and operands(i, True) is not None and operands(i) is None
        }
        totals = []
        for hypothetical in (False, True):
            total = Decimal(0)
            for item in required:
                if item.ingredient.normalized_name in pantry:
                    continue
                price = operands(item, hypothetical)
                if item.quantity is None or price is None:
                    total = None
                    break
                total += purchase_cost(item.quantity, price[0], price[1])[1]
            totals.append(total)
        gained = any(i.quantity is not None and (p := operands(i, True)) and p[2] for i in required)
        if gained:
            changed.append(recipe.id)
        costs.append(
            {
                "recipe_id": recipe.id,
                "pantry": sorted(pantry),
                "actual_whole_twd": str(totals[0]) if totals[0] is not None else None,
                "hypothetical_whole_twd": str(totals[1]) if totals[1] is not None else None,
            }
        )
    for budget in (0, 20, 50, 100, 200, 500, 1000):
        counts = {}
        for label, field in (
            ("actual", "actual_whole_twd"),
            ("hypothetical", "hypothetical_whole_twd"),
        ):
            eligible = [r for r in costs if r[field] is not None and Decimal(r[field]) <= budget]
            counts[label + "_partial_pantry"] = len(eligible)
            counts[label + "_empty_pantry"] = sum(not r["pantry"] for r in eligible)
        budget_rows.append({"budget": budget, **counts})
    return {
        "research_only": True,
        "canonical": coverage(defaults),
        "pantry_pairs": coverage(defaults | pairs),
        "required_pairs": coverage(pairs),
        "actual_pantry_audit": pricing_coverage(session, now, pantry=True),
        "actual_required_audit": pricing_coverage(session, now),
        "active_recipe_count": len(recipes),
        "required_frequency": Counter(
            i.ingredient.normalized_name
            for r in recipes
            for i in r.ingredients
            if not i.is_optional
        ).most_common(),
        "hypothetical_recipes_gaining_quantified_evidence": len(changed),
        "fully_priceable_empty_pantry_actual": sum(
            not r["pantry"] and r["actual_whole_twd"] is not None for r in costs
        ),
        "fully_priceable_empty_pantry_hypothetical": sum(
            not r["pantry"] and r["hypothetical_whole_twd"] is not None for r in costs
        ),
        "budget_thresholds": budget_rows,
        "recipe_costs": costs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    parser.add_argument("--max-age-days", type=int, default=90)
    parser.add_argument("--catalog", action="store_true", help="Read-only development what-if")
    args = parser.parse_args()
    report = replay(
        json.loads(args.snapshot.read_text(encoding="utf-8")),
        as_of=args.as_of,
        max_age_days=args.max_age_days,
    )
    if args.catalog:
        from unittest.mock import patch

        from sqlalchemy import text
        from sqlalchemy.orm import Session

        from app.core.config import get_settings
        from app.core.database import engine_for_url
        from app.data.seed_catalog import check_development_target

        url = get_settings().sqlalchemy_database_url
        check_development_target(url, "ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech")
        engine = engine_for_url(url)
        try:
            with (
                Session(engine) as session,
                session.begin(),
                patch(
                    "urllib.request.urlopen", side_effect=AssertionError("Retail HTTP forbidden")
                ),
            ):
                session.execute(text("SET TRANSACTION READ ONLY"))
                report["catalog"] = catalog_impact(
                    session,
                    report["hypothetical_references"],
                    now=datetime.combine(args.as_of, datetime.min.time(), tzinfo=UTC),
                )
        finally:
            engine.dispose()
    # ASCII JSON also works when Windows redirects stdout using a legacy codec.
    print(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
