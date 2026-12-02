"""Apply reviewed Phase 1 evidence to historic imports in the caller's transaction."""

import json
from decimal import ROUND_CEILING, Decimal, localcontext
from math import prod
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.quantity_estimates import POLICY as ESTIMATE_POLICY
from app.core.quantity_estimates import binding, checksum, usable_quantity_estimate
from app.data.ingestion.parsers import digest
from app.models import RecipeTag
from app.repositories.recipes import list_recipe_candidates

MANIFEST = Path(__file__).with_name("phase1_evidence_repairs.json")
POLICY = "phase1-source-evidence-v1"
OPERATIONAL = {
    "content_hash",
    "curation",
    "quality_review",
    "quantity_estimates",
    "source_quantity_repairs",
}


def recipe_binding(recipe) -> str:
    return checksum(
        {
            "name": recipe.name,
            "instructions": recipe.instructions,
            "servings": recipe.servings,
            "ingredients": sorted(
                (i.ingredient.normalized_name, i.unit, i.source_measure, i.is_optional)
                for i in recipe.ingredients
            ),
        }
    )


def estimate(item, parts: list[dict], input_hash: str) -> dict:
    with localcontext() as context:
        context.prec = 50
        total = sum(
            (prod(Decimal(factor) for factor in part["factors"]) for part in parts),
            Decimal(0),
        )
        body = {
            "policy": ESTIMATE_POLICY,
            "input_hash": input_hash,
            "binding": binding(item),
            "unit": item.unit,
            "quantity": str(total.quantize(Decimal(".001"), rounding=ROUND_CEILING)),
            "unrounded_quantity": str(total),
            "quantity_rounding": "ceiling-0.001-v1",
            "parts": parts,
            "assumptions": [part["assumption"] for part in parts],
        }
    payload = body | {"checksum": checksum(body)}
    if usable_quantity_estimate(item, candidate=payload) != payload:
        raise ValueError("Invalid reviewed evidence quantity estimate")
    return payload


def promote_evidence_repairs(session: Session, *, dry_run: bool = True) -> dict:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    decisions = {(r["source"], r["external_id"]): r for r in manifest["recipes"]}
    if manifest["policy"] != POLICY or len(decisions) != len(manifest["recipes"]):
        raise ValueError("Invalid Phase 1 evidence manifest")
    input_hash = checksum(manifest)
    plan = []
    drift = quantities_planned = restrictions_planned = 0
    with session.no_autoflush:
        for recipe in list_recipe_candidates(session):
            row = recipe.import_record
            decision = decisions.get((row.source, row.external_id)) if row else None
            if not decision:
                continue
            data = row.data
            source = {k: v for k, v in data.items() if k not in OPERATIONAL}
            if (
                row.content_hash != decision["content_hash"]
                or row.content_hash != data.get("content_hash")
                or row.content_hash != digest(source)
                or recipe_binding(recipe) != decision["recipe_binding"]
            ):
                drift += 1
                continue
            quantities = []
            for item in recipe.ingredients:
                reviewed = decision["quantities"].get(item.ingredient.normalized_name)
                if not reviewed or item.quantity is not None or usable_quantity_estimate(item):
                    continue
                if (
                    reviewed["unit"] != item.unit
                    or reviewed["source_measure"] != item.source_measure
                ):
                    raise ValueError("Quantity evidence differs from its reviewed source line")
                if "exact" in reviewed:
                    value = Decimal(reviewed["exact"])
                    if not 0 < value < 1000000000 or value != value.quantize(Decimal(".001")):
                        raise ValueError("Invalid exact evidence quantity")
                else:
                    value = estimate(item, reviewed["parts"], input_hash)
                quantities.append((item, value))
            curation = dict(data.get("curation") or {})
            tags = {tag.name for tag in recipe.tags}
            new_tags = set()
            restriction = decision.get("restriction")
            restriction_update = False
            if restriction:
                old, new = restriction["before"], restriction["after"]
                uncertainty = sorted(curation.get("uncertain_restrictions", []))
                curated_tags = sorted(curation.get("tags", []))
                old_tags, reviewed_tags = set(old["tags"]), set(new["tags"])
                if (
                    not old_tags <= reviewed_tags
                    or reviewed_tags - old_tags - {"vegetarian", "vegan"}
                    or not set(new["uncertain_restrictions"]) <= set(old["uncertain_restrictions"])
                ):
                    raise ValueError("Invalid reviewed evidence restriction")
                if (
                    uncertainty == old["uncertain_restrictions"]
                    and tags == old_tags
                    and curated_tags == old["tags"]
                ):
                    curation["tags"] = new["tags"]
                    curation["uncertain_restrictions"] = new["uncertain_restrictions"]
                    new_tags = reviewed_tags - tags
                    restriction_update = True
                elif not (
                    uncertainty == new["uncertain_restrictions"]
                    and tags == reviewed_tags
                    and curated_tags == new["tags"]
                ):
                    drift += 1
            if quantities or restriction_update:
                plan.append((recipe, quantities, curation, new_tags))
                quantities_planned += len(quantities)
                restrictions_planned += int(restriction_update)
    if not dry_run:
        for recipe, quantities, curation, new_tags in plan:
            row = recipe.import_record
            estimates = dict(row.data.get("quantity_estimates") or {})
            updates = {}
            for item, value in quantities:
                if isinstance(value, Decimal):
                    item.quantity = value
                else:
                    estimates[item.ingredient.normalized_name] = value
            if estimates != (row.data.get("quantity_estimates") or {}):
                updates["quantity_estimates"] = estimates
            if curation != (row.data.get("curation") or {}):
                updates["curation"] = curation
            if updates:
                row.data = row.data | updates
            recipe.tags.extend(RecipeTag(name=name) for name in sorted(new_tags))
    return {
        "policy": POLICY,
        "dry_run": dry_run,
        "recipes_updated": len(plan),
        "quantities_planned": quantities_planned,
        "quantities_applied": 0 if dry_run else quantities_planned,
        "restrictions_planned": restrictions_planned,
        "restrictions_applied": 0 if dry_run else restrictions_planned,
        "recipes_skipped_for_drift": drift,
        "prices_changed": 0,
    }
