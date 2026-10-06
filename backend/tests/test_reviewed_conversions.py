"""Reviewed standard units retain native evidence and conservative selection."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.data.ingestion.mappings import MOA_PRODUCTS, TAICHUNG_PRODUCTS
from app.data.ingestion.normalize import normalize_measure
from app.data.ingestion.parsers import parse_prices
from app.data.price_conversions import converted_references
from app.data.price_sync import derive_references
from app.models import (
    DailyPriceReference,
    Ingredient,
    IngredientPrice,
    PriceObservation,
    RecipeIngredient,
)
from app.services.recommendations import price_evidence, reference_price

NOW = datetime(2026, 10, 6, 12, tzinfo=UTC)


def egg_references(prices):
    observations, _ = parse_prices(
        "taichung",
        [
            {"市場名稱": f"Market {index}", "訪價日期": "20261006", "雞蛋": price}
            for index, price in enumerate(prices)
        ],
        NOW,
    )
    references, _ = derive_references(observations, NOW)
    return observations, references


@pytest.mark.parametrize(
    "measure,expected",
    [("1 台斤", "600"), ("0.5臺斤", "300.0"), ("1½ 台斤", "900.0")],
)
def test_explicit_taiwan_jin_is_exact(measure, expected):
    assert normalize_measure(measure, "rice") == (Decimal(expected), "g")


@pytest.mark.parametrize("measure", ["1斤", "1 斤", "1 市斤", "1 港斤"])
def test_unqualified_or_other_regional_jin_remains_unresolved(measure):
    with pytest.raises(ValueError):
        normalize_measure(measure, "rice")


@pytest.mark.parametrize(
    "prices,expected",
    [
        (["0.05", "0.08"], "0.01"),
        (["60.00", "60.00"], "6.00"),
        (["60.01", "60.01"], "6.01"),
        (["60.00", "60.00", "60.01"], "6.01"),
    ],
)
def test_egg_piece_estimate_uses_native_totals_and_rounds_once(prices, expected):
    observations, parents = egg_references(prices)
    before = deepcopy((observations, parents))
    converted = converted_references(parents)
    assert len(converted) == 1
    data = converted[0]["data"]
    assert (data["unit"], data["reference_quantity"], data["rounded_price"]) == (
        "piece",
        "1",
        expected,
    )
    assert (observations, parents) == before
    reversed_parents, _ = derive_references(list(reversed(observations)), NOW)
    assert converted == converted_references(reversed_parents)
    assert converted_references(converted) == []  # no conversion chaining
    if prices == ["0.05", "0.08"]:
        # Converting the parent 0.02/100g would incorrectly ceil twice to 0.02/egg.
        assert parents[0]["data"]["rounded_price"] == "0.02"
        assert data["conversion"]["numerator"] == "7.80"
        assert data["conversion"]["denominator"] == "1200"


def test_converted_reference_keeps_parent_consensus_and_factor_provenance():
    observations, parents = egg_references(["60", "65", "70", "1400"])
    parent = parents[0]
    result = converted_references(parents)[0]
    data, conversion = result["data"], result["data"]["conversion"]
    assert data["sample_count"] == 3
    assert len(data["excluded_observations"]) == 1
    assert data["observation_fingerprints"] == parent["data"]["observation_fingerprints"]
    assert data["raw_row_hashes"] == parent["data"]["raw_row_hashes"]
    assert len(observations) == 4  # raw gross-mass evidence is never rewritten
    assert conversion["parent_reference_fingerprint"] == parent["fingerprint"]
    assert conversion["evidence_class"] == "standard_unit"
    assert conversion["grams_per_target_unit"] == "60"
    assert conversion["factor_url"].startswith("https://eng.moa.gov.tw/")
    assert conversion["reviewed_at"] == "2026-10-06"
    assert "not a directly observed price per egg" in conversion["limitations"]


@pytest.mark.parametrize(
    "changes",
    [
        {"canonical": "sweet corn"},
        {"canonical": "peanut"},
        {"canonical": "chicken breast"},
        {"canonical": "chicken thigh"},
        {"canonical": "white fish"},
        {"unit": "ml"},
        {"source": "moa-trade"},
    ],
)
def test_no_density_other_source_or_unreviewed_yield_conversion(changes):
    _, parents = egg_references(["60"])
    parents[0]["data"].update(changes)
    assert converted_references(parents) == []


def test_ambiguous_whole_products_do_not_silently_price_edible_cuts():
    assert TAICHUNG_PRODUCTS.get("肉雞") not in {"chicken breast", "chicken thigh"}
    assert TAICHUNG_PRODUCTS.get("吳郭魚") != "white fish"
    assert MOA_PRODUCTS.get("玉米-甜軟殼") != "sweet corn"
    assert MOA_PRODUCTS.get("落花生-生") != "peanut"


def priced_requirement():
    ingredient = Ingredient(name="egg", normalized_name="egg")
    item = RecipeIngredient(ingredient=ingredient, quantity=Decimal("2"), unit="piece")
    return ingredient, item


def add_price(ingredient, fingerprint, amount, *, kind=None, conversion=None, age=0):
    price = IngredientPrice(
        ingredient=ingredient,
        quantity=Decimal("1"),
        unit="piece",
        estimated_price=Decimal(amount),
        currency="TWD",
        source="test pricing evidence",
        observed_at=NOW - timedelta(days=age),
    )
    if kind:
        price.daily_reference = DailyPriceReference(
            fingerprint=fingerprint,
            source="test-source",
            dataset="test-dataset",
            kind=kind,
            is_current=True,
            data={"conversion": conversion} if conversion else {},
        )
    return price


def test_direct_wholesale_beats_standard_retail_then_fallback_regardless_of_input_order():
    ingredient, item = priced_requirement()
    fallback = add_price(ingredient, "fallback", "4.00")
    standard = add_price(
        ingredient,
        "converted",
        "6.00",
        kind="retail",
        conversion={"evidence_class": "standard_unit"},
    )
    direct = add_price(ingredient, "direct", "8.00", kind="wholesale", age=1)
    assert reference_price(item, "TWD", now=NOW) is direct
    ingredient.prices.reverse()
    assert reference_price(item, "TWD", now=NOW) is direct
    direct.daily_reference.is_current = False
    assert reference_price(item, "TWD", now=NOW) is standard
    standard.daily_reference.is_current = False
    assert reference_price(item, "TWD", now=NOW) is fallback


@pytest.mark.parametrize("age", [31, -1])
def test_stale_or_future_converted_reference_cannot_displace_fallback(age):
    ingredient, item = priced_requirement()
    fallback = add_price(ingredient, "fallback", "4.00")
    add_price(
        ingredient,
        "converted",
        "6.00",
        kind="retail",
        conversion={"evidence_class": "standard_unit"},
        age=age,
    )
    assert reference_price(item, "TWD", now=NOW) is fallback
    assert price_evidence(fallback) == "synthetic"


@pytest.mark.parametrize("age,usable", [(0, True), (30, True), (31, False), (-1, False)])
@pytest.mark.parametrize("naive_datetime", [False, True])
def test_standalone_official_observation_obeys_same_freshness_as_daily_reference(
    age, usable, naive_datetime
):
    ingredient, item = priced_requirement()
    fallback = add_price(ingredient, "fallback", "4.00", age=365)
    official = add_price(ingredient, "official", "6.00", age=age)
    official.observation = PriceObservation(fingerprint="official", kind="retail")
    if naive_datetime:
        official.observed_at = official.observed_at.replace(tzinfo=None)
    assert price_evidence(official) == "direct_official"
    assert reference_price(item, "TWD", now=NOW) is (official if usable else fallback)
    ingredient.prices.reverse()
    assert reference_price(item, "TWD", now=NOW) is (official if usable else fallback)


def test_standalone_observation_uses_published_taipei_calendar_day():
    ingredient, item = priced_requirement()
    fallback = add_price(ingredient, "fallback", "4.00", age=365)
    official = add_price(ingredient, "official", "6.00")
    official.observation = PriceObservation(fingerprint="official", kind="retail")
    # Published observation days are stored at UTC midnight; local day is already Oct 7.
    midnight_taipei = datetime(2026, 10, 6, 17, tzinfo=UTC)
    official.observed_at = datetime(2026, 10, 7, tzinfo=UTC)
    assert reference_price(item, "TWD", now=midnight_taipei) is official
    official.observed_at = datetime(2026, 10, 8, tzinfo=UTC)
    assert reference_price(item, "TWD", now=midnight_taipei) is fallback
