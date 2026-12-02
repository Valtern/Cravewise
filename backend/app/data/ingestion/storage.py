"""Transactional staging and append-only, explicitly reviewed catalog promotion."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ingredients import ANIMAL_TAGS, RESTRICTION_TAGS, UNITS
from app.core.pricing import STALE_DAYS
from app.core.recipe_rights import ATTRIBUTED_SOURCES, recipe_credit
from app.data.ingestion.mappings import CANONICAL
from app.data.ingestion.parsers import Batch
from app.data.recipe_quality import review_for
from app.models import (
    ImportedRecipe,
    Ingredient,
    IngredientPrice,
    PriceObservation,
    Recipe,
    RecipeIngredient,
    RecipeTag,
)


def observation_fields(data: dict) -> dict:
    fields = dict(data)
    fields.pop("raw_row_hash", None)
    for key in ("fetched_at", "observed_at"):
        fields[key] = datetime.fromisoformat(fields[key])
    for key in ("price", "quantity", "source_quantity"):
        fields[key] = Decimal(fields[key])
    return fields


def stage_batch(session: Session, batch: Batch, *, dry_run: bool = True) -> dict:
    """Caller owns one transaction. A dry run never adds, flushes or changes objects."""
    counts = {key: 0 for key in ("recipes_added", "recipes_updated", "prices_added", "unchanged")}
    with session.no_autoflush:
        for data in batch.recipes:
            row = session.scalar(
                select(ImportedRecipe).where(
                    ImportedRecipe.source == data.get("source", "themealdb"),
                    ImportedRecipe.external_id == data["external_id"],
                )
            )
            if row and row.content_hash == data["content_hash"]:
                counts["unchanged"] += 1
                continue
            if row and row.recipe_id:
                raise ValueError("Promoted recipe source changed; explicit re-curation required")
            counts["recipes_updated" if row else "recipes_added"] += 1
            if not dry_run:
                fields = {
                    "source": data.get("source", "themealdb"),
                    "external_id": data["external_id"],
                    "source_url": data["source_url"],
                    "fetched_at": datetime.fromisoformat(data["fetched_at"]),
                    "content_hash": data["content_hash"],
                    "data": data,
                }
                if row:
                    for key, value in fields.items():
                        setattr(row, key, value)
                else:
                    session.add(ImportedRecipe(**fields))
        for data in batch.prices:
            row = session.scalar(
                select(PriceObservation).where(PriceObservation.fingerprint == data["fingerprint"])
            )
            if row:
                counts["unchanged"] += 1
                continue
            counts["prices_added"] += 1
            if not dry_run:
                session.add(PriceObservation(**observation_fields(data)))
    return counts


class RecipeReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Literal[
        "themealdb",
        "wikibooks",
        "usda",
        "nhlbi",
        "basedcooking",
        "maff",
        "hansik",
        "howtocook",
        "manual",
    ] = "themealdb"
    external_id: str = Field(min_length=1, max_length=80)
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    servings: int | None = Field(gt=0)
    prep_minutes: int | None = Field(ge=0)
    tags: list[str]
    restrictions_reviewed: bool
    rights_reviewed: bool
    rights_review_note: str = Field(default="", max_length=2000)
    uncertain_restrictions: list[str] = Field(default_factory=list)


class Promotion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipes: list[RecipeReview] = Field(default_factory=list, max_length=1000)
    prices: list[str] = Field(default_factory=list, max_length=20000)


def promote(
    session: Session,
    selection: Promotion,
    *,
    dry_run: bool = True,
    allow_stale_prices: bool = False,
    now: datetime | None = None,
    canonical_additions: dict | None = None,
    quality_reviews: dict | None = None,
) -> dict:
    """Validate ALL selected records before mutation; no deletion or inferred diets."""
    now = now or datetime.now(UTC)
    canonical = CANONICAL
    if canonical_additions:
        if CANONICAL.keys() & canonical_additions.keys():
            raise ValueError("Offline canonical declarations cannot replace existing identities")
        canonical = CANONICAL | canonical_additions
    recipe_plan, price_plan = [], []
    if len({(r.source, r.external_id) for r in selection.recipes}) != len(selection.recipes):
        raise ValueError("Duplicate recipe selection")
    if len(set(selection.prices)) != len(selection.prices):
        raise ValueError("Duplicate price selection")
    with session.no_autoflush:
        for review in selection.recipes:
            row = session.scalar(
                select(ImportedRecipe).where(
                    ImportedRecipe.source == review.source,
                    ImportedRecipe.external_id == review.external_id,
                )
            )
            if not row or row.content_hash != review.content_hash or row.data["issues"]:
                raise ValueError("Recipe missing, quarantined or changed since review")
            if not review.restrictions_reviewed or not review.rights_reviewed:
                raise ValueError("Explicit restriction and content-rights review required")
            if row.source in ATTRIBUTED_SOURCES and not review.rights_review_note.strip():
                raise ValueError("Reviewed sources require a recorded license and attribution note")
            if row.source in ATTRIBUTED_SOURCES and not recipe_credit(row.data)["license_url"]:
                raise ValueError("Reviewed source license URL required for distributed text")
            known_tags = RESTRICTION_TAGS | {"vegetarian", "vegan"}
            if not set(review.tags) <= known_tags or len(set(review.tags)) != len(review.tags):
                raise ValueError("Invalid reviewed tags")
            if any(
                item.get("canonical") not in canonical or item.get("unit") not in UNITS
                for item in row.data["ingredients"]
            ):
                raise ValueError("Recipe requires a reviewed canonical identity and unit")
            contains = {
                tag
                for item in row.data["ingredients"]
                for tag in canonical[item["canonical"]]["tags"]
            }
            if not contains <= set(review.tags):
                raise ValueError("Review cannot remove curated contains-* classifications")
            uncertainty = {
                restriction
                for item in row.data["ingredients"]
                for restriction in canonical[item["canonical"]].get("uncertain_restrictions", [])
            }
            valid_uncertainty = {tag.removeprefix("contains-") for tag in RESTRICTION_TAGS}
            if (
                not set(review.uncertain_restrictions) <= valid_uncertainty
                or len(set(review.uncertain_restrictions)) != len(review.uncertain_restrictions)
                or not uncertainty <= set(review.uncertain_restrictions)
            ):
                raise ValueError("Review must retain known ingredient restriction uncertainty")
            if "vegetarian" in review.tags or "vegan" in review.tags:
                # Source-reviewed origins cover foods absent from the finite
                # contains-* enum, such as lamb or gelatin. Missing declarations
                # never establish a diet; the explicit review is still required.
                animal_constituents = set()
                for item in row.data["ingredients"]:
                    for metadata in (canonical[item["canonical"]], item):
                        declared = metadata.get("animal_constituents", [])
                        if not isinstance(declared, list) or any(
                            not isinstance(value, str) or not value.strip() for value in declared
                        ):
                            raise ValueError("Invalid reviewed animal constituent declarations")
                        animal_constituents.update(declared)
                forbidden = ANIMAL_TAGS | (
                    {"contains-dairy", "contains-egg"} if "vegan" in review.tags else set()
                )
                if forbidden & set(review.tags) or (
                    animal_constituents
                    if "vegan" in review.tags
                    else animal_constituents - {"egg", "milk", "dairy", "honey"}
                ):
                    raise ValueError("Diet review contradicts ingredients")
                if {f"contains-{r}" for r in review.uncertain_restrictions} & forbidden:
                    raise ValueError("Diet review has unresolved ingredient composition")
            quantities = {}
            measures = {}
            optional = {}
            for item in row.data["ingredients"]:
                key = (item["canonical"], item["unit"])
                optional[key] = optional.get(key, True) and item.get("is_optional", False)
                quantity = item.get("quantity")
                if quantity is None:
                    if (
                        item.get("quantity_policy") != "source-measure-pantry-required"
                        or not item.get("source_measure", "").strip()
                    ):
                        raise ValueError(
                            "Unpriced source measure requires an explicit pantry-only review"
                        )
                    quantities[key] = None
                elif isinstance(quantity, (float, bool)):
                    raise ValueError("Reviewed quantities must use exact decimal strings")
                elif key not in quantities or quantities[key] is not None:
                    quantities[key] = quantities.get(key, Decimal(0)) + Decimal(quantity)
                if item.get("source_measure"):
                    measures.setdefault(key, []).append(item["source_measure"])
            if len({name for name, _ in quantities}) != len(quantities):
                raise ValueError("Same ingredient uses incompatible units")
            if any(
                q is not None
                and (
                    not q.is_finite()
                    or q <= 0
                    or q >= Decimal("1000000000")
                    or q != q.quantize(Decimal(".001"))
                )
                for q in quantities.values()
            ):
                raise ValueError("Exact quantity exceeds catalog precision; do not round silently")
            if len(row.data["name"]) > 200:
                raise ValueError("Recipe name exceeds catalog limit")
            cuisine = row.data.get("cuisine")
            if cuisine is not None and (
                not isinstance(cuisine, str) or not cuisine.strip() or len(cuisine) > 80
            ):
                raise ValueError("Recipe cuisine must be a nonblank source-reviewed string <=80")
            if len(f"{row.source} / {row.external_id} / {row.source_url}") > 300:
                raise ValueError("Recipe source identity exceeds catalog limit")
            if row.recipe_id:
                if row.data.get("curation") != review.model_dump():
                    raise ValueError("Previously promoted review differs; no automatic overwrite")
            else:
                recipe_plan.append((row, review, quantities, measures, optional))
        for fingerprint in selection.prices:
            row = session.scalar(
                select(PriceObservation).where(PriceObservation.fingerprint == fingerprint)
            )
            if not row:
                raise ValueError("Selected price observation does not exist")
            if (
                not row.price_id
                and not allow_stale_prices
                and now.date() - row.observed_at.date() > timedelta(days=STALE_DAYS)
            ):
                raise ValueError("Stale price requires explicit --allow-stale-prices")
            if not row.price_id:
                price_plan.append(row)
    if dry_run:
        return {"recipes_added": len(recipe_plan), "prices_added": len(price_plan)}
    ingredients = {item.normalized_name: item for item in session.scalars(select(Ingredient))}

    def ingredient(name: str) -> Ingredient:
        if name not in ingredients:
            ingredients[name] = Ingredient(name=name, normalized_name=name)
            session.add(ingredients[name])
        return ingredients[name]

    for row, review, quantities, measures, optional in recipe_plan:
        instructions = row.data["instructions"]
        if row.source in ATTRIBUTED_SOURCES:
            credit = recipe_credit(row.data)
            instructions += (
                (
                    "\n\nAdapted from Wikibooks contributors: "
                    if row.source == "wikibooks"
                    else "\n\nSource: " + credit["credit"] + ": "
                )
                + row.data.get("revision_url", row.source_url)
                + ("\nLicense: " if row.source == "wikibooks" else "\nSource publication: ")
                + credit["license_url"]
                + "\nChanges: "
                + credit["changes"]
            )
            for extra in row.data["license"].get("additional_attribution", []):
                instructions += "\n" + extra["credit"] + " " + extra["url"]
            if review.uncertain_restrictions:
                instructions += (
                    "\nIngredient composition varies; this recipe is withheld for declared "
                    + ", ".join(review.uncertain_restrictions)
                    + " restrictions."
                )
        recipe = Recipe(
            name=row.data["name"],
            cuisine=row.data.get("cuisine"),
            description=(
                row.data.get("preparation_note") or row.data.get("timing_review", {}).get("note")
            ),
            instructions=instructions,
            prep_minutes=review.prep_minutes,
            servings=review.servings,
            source=f"{row.source} / {row.external_id} / {row.source_url}",
        )
        recipe.ingredients = [
            RecipeIngredient(
                ingredient=ingredient(name),
                quantity=q,
                unit=unit,
                source_measure="; ".join(measures.get((name, unit), [])) or None,
                is_optional=optional[name, unit],
            )
            for (name, unit), q in sorted(quantities.items())
        ]
        recipe.tags = [RecipeTag(name=tag) for tag in sorted(review.tags)]
        session.add(recipe)
        session.flush()
        row.recipe_id = recipe.id
        row.data = row.data | {"curation": review.model_dump()}
        quality = review_for(row.data)
        if quality_reviews and (offline := quality_reviews.get((row.source, row.external_id))):
            if quality and quality != offline:
                raise ValueError("Offline quality review cannot replace an existing review")
            quality = offline
        if quality:
            row.data = row.data | {"quality_review": quality}
    for row in price_plan:
        price = IngredientPrice(
            ingredient=ingredient(row.canonical),
            quantity=row.quantity,
            unit=row.unit,
            estimated_price=row.price,
            currency=row.currency,
            source=f"Official Taiwan {row.dataset} / {row.kind}",
            observed_at=row.observed_at,
        )
        session.add(price)
        row.price_record = price
    return {"recipes_added": len(recipe_plan), "prices_added": len(price_plan)}
