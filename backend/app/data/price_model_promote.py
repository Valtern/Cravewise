"""Explicit offline development-only model promotion. No external acquisition."""

import argparse
import json
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.core.modeled_prices import MODEL_SOURCE, usable_model
from app.data.price_model import load_inputs, modeled_references
from app.data.seed_catalog import check_development_target
from app.models import DailyPriceReference, Ingredient, IngredientPrice

DEVELOPMENT_HOST = "ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech"


def save_models(
    session: Session, references: list[dict], now: datetime, *, replace_all: bool = True
) -> dict:
    """Immutable model records; archive only this source, never source observations."""
    ingredients = {r.normalized_name: r for r in session.scalars(select(Ingredient))}
    old = list(
        session.scalars(
            select(DailyPriceReference)
            .where(DailyPriceReference.source == MODEL_SOURCE)
            .options(joinedload(DailyPriceReference.price_record))
        )
    )
    by_hash = {r.fingerprint: r for r in old}
    current = {(r.data["canonical"], r.data["unit"]): r for r in old if r.is_current}
    added = activated = 0
    staged = []
    keys = set()
    for ref in references:
        data = ref["data"]
        ingredient = ingredients.get(data["canonical"])
        key = (data["canonical"], data["unit"])
        if key in keys:
            raise ValueError("Duplicate model dimension")
        keys.add(key)
        if ingredient is None:
            raise ValueError("Unknown model ingredient")
        price = IngredientPrice(
            ingredient=Ingredient(name=data["canonical"], normalized_name=data["canonical"]),
            quantity=Decimal(data["reference_quantity"]),
            unit=data["unit"],
            estimated_price=Decimal(data["rounded_price"]),
            currency="TWD",
            source=f"Modeled Taiwan {data['method']} / {data['policy']}",
            observed_at=datetime.fromisoformat(data["modeled_on"]).replace(tzinfo=UTC),
        )
        candidate = DailyPriceReference(
            source=MODEL_SOURCE,
            dataset="model-v2",
            kind="retail",
            data=data,
            fingerprint=ref["fingerprint"],
            price_record=price,
            is_current=True,
        )
        if not usable_model(price, now.date()):
            raise ValueError("Invalid or expired model promotion")
        staged.append((ref, candidate))
        # Validate the entire batch before any database mutations.
    for ref, candidate in staged:
        data = ref["data"]
        key = (data["canonical"], data["unit"])
        previous = current.get(key)
        if previous and previous.data["modeled_on"] > data["modeled_on"]:
            continue
        row = by_hash.get(ref["fingerprint"])
        if row is not None and not row.is_current:
            continue  # Replaying an archived manifest cannot roll back a newer input version.
        if row is None:
            row = candidate
            row.price_record.ingredient = ingredients[data["canonical"]]
            session.add(row)
            by_hash[row.fingerprint] = row
            added += 1
        if previous is not row:
            if previous:
                previous.is_current = False
            row.is_current = True
            current[key] = row
            activated += 1
    for key, row in current.items():
        if replace_all and key not in keys:
            row.is_current = False
    session.flush()
    return dict(
        added=added, activated=activated, model_source=MODEL_SOURCE, observations_modified=0
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--expected-host")
    args = parser.parse_args()
    inputs = load_inputs()
    # Frozen reviewed dimensions only; quantities are never inferred here.
    from pathlib import Path

    catalog = json.loads(
        Path(__file__).with_name("price_model_catalog.json").read_text(encoding="utf8")
    )
    pairs = {(r["canonical"], r["unit"]) for r in catalog["ingredients"]}
    pairs |= {(i["canonical"], i["unit"]) for r in catalog["recipes"] for i in r["ingredients"]}
    refs = modeled_references(inputs, pairs)
    report = dict(write=False, references=len(refs))
    if args.write:
        settings = get_settings()
        # Deliberately no fallback to a configured host: operator must name development.
        if args.expected_host != DEVELOPMENT_HOST:
            raise ValueError("Only the verified development endpoint is supported")
        check_development_target(settings.sqlalchemy_database_url, args.expected_host)
        engine = engine_for_url(settings.sqlalchemy_database_url)
        try:
            with Session(engine) as session, session.begin():
                report = save_models(session, refs, datetime.now(UTC)) | dict(write=True)
        finally:
            engine.dispose()
    print(json.dumps(report))


if __name__ == "__main__":
    main()
