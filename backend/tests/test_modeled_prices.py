"""Database-only recommendations preserve priority, provenance and exact budgets."""

import urllib.request
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from test_recommendations import meal, requirement

from app.data.price_model import load_inputs, modeled_references
from app.models import DailyPriceReference, IngredientPrice
from app.schemas.constraints import MealSearchConstraints
from app.services import recommendations
from app.services.recommendations import reference_price

NOW = datetime(2026, 10, 7, 12, tzinfo=UTC)


def model_item():
    item = requirement("plain flour", "33", "g", price="99")
    data = modeled_references(load_inputs(), {("plain flour", "g")})[0]
    price = IngredientPrice(quantity=Decimal(100), unit="g", currency="TWD", observed_at=NOW)
    price.id = 2
    price.ingredient = item.ingredient
    price.estimated_price = Decimal(data["data"]["rounded_price"])
    price.daily_reference = DailyPriceReference(
        source="price-model-v2", dataset="model-v2", kind="retail", is_current=True, **data
    )
    item.ingredient.prices = [item.ingredient.prices[0], price]
    return item, price


def test_customer_path_never_generates_models_or_fetches_prices(monkeypatch):
    item, price = model_item()
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("Customer HTTP"))
    import app.data.price_model as offline

    monkeypatch.setattr(
        offline, "modeled_references", lambda *a, **k: pytest.fail("Customer model generation")
    )

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW

    monkeypatch.setattr(recommendations, "datetime", Clock)
    first = recommendations.evaluate_recipe(meal([item]), MealSearchConstraints(budget=100))
    assert first == recommendations.evaluate_recipe(meal([item]), MealSearchConstraints(budget=100))
    assert first.missing_ingredients[0].pricing.observed_at is None
    assert first.missing_ingredients[0].pricing.modeled_on.isoformat() == "2026-10-07"
    assert first.missing_ingredients[0].pricing.basis == "modeled_reference"
    assert first.missing_ingredients[0].pricing.model["policy"] == "price-model-v2.1"
    total = first.estimated_additional_cost
    assert total == sum(r.estimated_cost for r in first.missing_ingredients)
    assert (
        recommendations.evaluate_recipe(
            meal([item]), MealSearchConstraints(budget=total - Decimal(".01"))
        )
        is None
    )
    assert (
        recommendations.evaluate_recipe(meal([item]), MealSearchConstraints(budget=total)) == first
    )


@pytest.mark.parametrize(
    "change",
    ["checksum", "price", "unit", "policy", "future", "expired", "archived", "missing", "null"],
)
def test_corrupt_model_cannot_replace_fallback(change):
    item, price = model_item()
    if change == "checksum":
        price.daily_reference.fingerprint = "0" * 64
    if change == "price":
        price.estimated_price += 1
    if change == "unit":
        price.unit = "ml"
    if change == "policy":
        price.daily_reference.data["policy"] = "unknown"
    if change == "future":
        price.daily_reference.data["modeled_on"] = "2026-10-08"
    if change == "expired":
        price.daily_reference.data["modeled_on"] = "2026-01-01"
    if change == "archived":
        price.daily_reference.is_current = False
    if change == "missing":
        del price.daily_reference.data["input_hash"]
    if change == "null":
        price.daily_reference.data = None
    assert reference_price(item, "TWD", now=NOW).id == 1


def test_direct_and_reviewed_evidence_outrank_model_and_expiry_is_explicit():
    item, price = model_item()
    assert reference_price(item, "TWD", now=NOW) == price
    # Model horizon is explicit, rather than relabelled as 90-day observed evidence.
    assert reference_price(item, "TWD", now=NOW + timedelta(days=90)) == price
    assert reference_price(item, "TWD", now=NOW + timedelta(days=91)).id == 1
    direct = item.ingredient.prices[0]
    direct.observed_at = NOW
    direct.daily_reference = DailyPriceReference(
        source="taichung", kind="wholesale", is_current=True, data={}, fingerprint="direct"
    )
    assert reference_price(item, "TWD", now=NOW) == direct
