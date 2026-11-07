"""Small hand-authored official response shapes; CI never uses external APIs."""

from datetime import UTC, datetime
from decimal import Decimal
from io import BytesIO
from urllib.error import HTTPError

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.pricing import purchase_cost
from app.data.ingestion import cli
from app.data.ingestion.cli import fetch_batch, fetch_json
from app.data.ingestion.mappings import CANONICAL, MEAL_ALIASES, MOA_PRODUCTS, TAICHUNG_PRODUCTS
from app.data.ingestion.normalize import ingredient_alias, normalize_measure, observation_date
from app.data.ingestion.parsers import Batch, parse_meals, parse_prices
from app.data.ingestion.storage import Promotion, RecipeReview, promote, stage_batch
from app.models import (
    ImportedRecipe,
    Ingredient,
    IngredientPrice,
    PriceObservation,
    RecipeIngredient,
)
from app.schemas.recipes import recipe_summary
from app.services.recommendations import reference_price

NOW = datetime(2026, 10, 5, tzinfo=UTC)
URL = "https://www.themealdb.com/api/json/v1/{API_KEY}/search.php?f=r"


def meal(**changes):
    return {
        "idMeal": "12345",
        "strMeal": "Rice with eggs",
        "strInstructions": "Cook the rice. Cook the eggs and serve.",
        "strIngredient1": "Rice",
        "strMeasure1": "100g",
        "strIngredient2": "Eggs",
        "strMeasure2": "2",
        "strSource": "https://example.org/original",
        "strTags": "Vegan",  # Intentionally false source label; never promoted as a safety tag.
        **changes,
    }


def trade(**changes):
    return {
        "交易日期": "115.10.04",
        "作物名稱": "胡蘿蔔-清洗",
        "平均價": Decimal("60.25"),
        "市場名稱": "台北一",
        "市場代號": "109",
        "作物代號": "SA9",
        **changes,
    }


def sample_batch():
    recipes, recipe_report = parse_meals([(URL, {"meals": [meal()]})], NOW)
    prices, price_report = parse_prices("moa-trade", [trade()], NOW)
    return Batch(recipes, prices, {"themealdb": recipe_report, "moa-trade": price_report})


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.mark.parametrize(
    ("measure", "canonical", "quantity", "unit"),
    [
        ("0.5 kg", "rice", "500", "g"),
        ("100g", "rice", "100", "g"),
        ("1 1/2 l", "milk", "1500", "ml"),
        ("1/4 kg", "carrot", "250", "g"),
        ("1 oz", "rice", "28.349523125", "g"),
        ("2 lbs", "rice", "907.18474", "g"),
        ("1 metric tsp", "water", "5", "ml"),
        ("2 metric tbsp", "water", "30", "ml"),
        ("1 us fl oz", "water", "29.5735295625", "ml"),
        ("1 imperial fl oz", "water", "28.4130625", "ml"),
        ("2", "egg", "2", "piece"),
        ("2 pieces", "onion", "2", "piece"),
    ],
)
def test_exact_measure(measure, canonical, quantity, unit):
    assert normalize_measure(measure, canonical) == (Decimal(quantity), unit)


@pytest.mark.parametrize(
    "measure",
    [
        "1 cup",
        "1 tsp",
        "1 tbsp",
        "1 fl oz",
        "pinch",
        "handful",
        "1 bunch",
        "1 can",
        "1 packet",
        "to taste",
        "some",
        "as needed",
        "1/0 g",
        "1/3 g",
        "2/3 g",
        "2",
        "2 chopped",
        "1 clove",
        "0g",
        "-1g",
        "NaN g",
        "1000000000g",
        "1-2 kg",
    ],
)
def test_ambiguous_measures_quarantined(measure):
    with pytest.raises(ValueError):
        normalize_measure(measure, "rice")


def test_exact_aliases_not_fuzzy_translation():
    assert ingredient_alias("  Spring   Onions ") == "green onion"
    assert ingredient_alias("onion powder") == "onion powder"
    assert ingredient_alias("onion flakes blend") is None
    assert ingredient_alias("洋蔥") is None
    assert ingredient_alias("mixed sauce") is None
    assert set(MEAL_ALIASES.values()) <= set(CANONICAL)
    assert set(TAICHUNG_PRODUCTS.values()) <= set(CANONICAL)
    assert set(MOA_PRODUCTS.values()) <= set(CANONICAL)


def test_recipe_provenance_and_original_strings():
    batch = sample_batch()
    recipe = batch.recipes[0]
    assert recipe["ingredients"][1] == {
        "original": "Eggs",
        "measure": "2",
        "canonical": "egg",
        "quantity": "2",
        "unit": "piece",
    }
    assert recipe["external_id"] == "12345"
    assert recipe["source_url"] == URL
    assert recipe["fetched_at"] == NOW.isoformat()
    assert recipe["original_source"] == "https://example.org/original"
    assert "servings" not in recipe and "prep_minutes" not in recipe
    assert batch.reports["themealdb"]["normalizable"] == 1


def test_unknown_ingredient_and_measure_are_visible():
    recipes, report = parse_meals(
        [(URL, {"meals": [meal(strIngredient1="Mystery mix", strMeasure1="1 cup")]})], NOW
    )
    assert recipes[0]["issues"]
    assert report["normalizable"] == 0
    assert report["quarantined"] == 1
    assert report["unmapped_ingredients"] == {"Mystery mix": 1}
    assert report["unsupported_measures"] == {"1 cup": 1}


def test_empty_slots_duplicates_and_malformed_recipes():
    data = meal(strIngredient3="", strMeasure3="")
    recipes, report = parse_meals([(URL, {"meals": [data, data, {}, None]})], NOW)
    assert len(recipes) == 1
    assert report["duplicates"] == 1 and report["malformed"] == 2
    with pytest.raises(ValueError, match="Conflicting duplicate"):
        parse_meals([(URL, {"meals": [data, meal(strMeasure1="200g")]})], NOW)
    assert parse_meals([(URL, {"meals": None})], NOW)[0] == []
    with pytest.raises(ValueError):
        parse_meals([(URL, {"invalid": []})], NOW)


def test_price_unit_source_and_dates_not_fetch_time():
    values, report = parse_prices("moa-trade", [trade(交易日期="114.01.02")], NOW)
    value = values[0]
    assert value["price"] == "60.25"
    assert (value["quantity"], value["unit"]) == ("1000", "g")
    assert (value["source_quantity"], value["source_unit"]) == ("1", "kg")
    assert value["observed_at"] == "2025-01-02T00:00:00+00:00"
    assert value["fetched_at"] == NOW.isoformat()
    assert value["dataset"] == "8066"
    assert value["source_market_code"] == "109" and value["source_product_code"] == "SA9"
    assert report["stale_mapped_observations"] == 1
    assert report["oldest_observation"] == report["newest_observation"] == "2025-01-02"
    unrounded, conservative = purchase_cost(
        Decimal("100"), Decimal(value["price"]), Decimal(value["quantity"])
    )
    assert unrounded == Decimal("6.025")
    assert conservative == Decimal("7")


def test_taichung_jin_is_600g_and_zero_is_unavailable():
    values, report = parse_prices(
        "taichung",
        [
            {
                "訪價日期": "115/10/4",
                "市場名稱": "第二市場",
                "洋蔥(內銷)": "30",
                "胡蘿蔔": "0",
                "未知品項": "25",
            }
        ],
        NOW,
    )
    assert len(values) == 1
    assert values[0]["quantity"] == "600" and values[0]["kind"] == "retail"
    assert report["rejected_observations_or_rows"] == 1
    assert report["unmapped_observations"] == 1


def test_finished_glutinous_rice_is_distinct_from_japonica_and_paddy():
    values, report = parse_prices(
        "moa-rice",
        [
            {
                "pt_date_day": "115.10.4",
                "CityName": "台中市",
                "pt_1japt_price": "48.18",
                "pt_2japt_price": "3973",
                "pt_4japt_price": "2532",
                "pt_1glutrt_price": "58.29",
            }
        ],
        NOW,
    )
    assert {row["canonical"] for row in values} == {"rice", "glutinous rice"}
    assert {(row["quantity"], row["price"]) for row in values} == {
        ("1000", "48.18"),
        ("100000", "3973.00"),
        ("1000", "58.29"),
    }
    assert report["retail_observations"] == 2
    assert report["wholesale_observations"] == 1
    assert report["unmapped_observations"] == 1


@pytest.mark.parametrize(
    "price", [None, "", "bad", "NaN", "Infinity", "-1", "0", True, 1.25, "1.001"]
)
def test_malformed_prices_rejected(price):
    values, report = parse_prices("moa-trade", [trade(平均價=price)], NOW)
    assert not values
    assert report["rejected_observations_or_rows"] == 1


@pytest.mark.parametrize("date", [None, "today", "115.13.01", "115.02.30", "2027-01-01"])
def test_malformed_or_future_dates_not_replaced_by_today(date):
    values, report = parse_prices("moa-trade", [trade(交易日期=date)], NOW)
    assert not values and report["rejected_observations_or_rows"] == 1


def test_staging_idempotent_price_history_and_dry_run_no_mutation(db):
    batch = sample_batch()
    plan = stage_batch(db, batch)
    assert plan["recipes_added"] == plan["prices_added"] == 1
    assert not db.new and not db.dirty
    assert db.scalar(select(func.count(ImportedRecipe.id))) == 0
    stage_batch(db, batch, dry_run=False)
    db.commit()
    assert stage_batch(db, batch) == {
        "recipes_added": 0,
        "recipes_updated": 0,
        "prices_added": 0,
        "unchanged": 2,
    }
    stage_batch(db, batch, dry_run=False)
    db.commit()
    changed = sample_batch()
    changed.prices, _ = parse_prices("moa-trade", [trade(平均價="62.00")], NOW)
    stage_batch(db, changed, dry_run=False)
    db.commit()
    assert db.scalar(select(func.count(PriceObservation.id))) == 2
    assert db.scalar(select(func.count(ImportedRecipe.id))) == 1


def review_for(batch):
    return Promotion.model_validate(
        {
            "recipes": [
                {
                    "external_id": "12345",
                    "content_hash": batch.recipes[0]["content_hash"],
                    "prep_minutes": 20,
                    "servings": 2,
                    "tags": ["contains-egg"],
                    "restrictions_reviewed": True,
                    "rights_reviewed": True,
                }
            ],
            "prices": [batch.prices[0]["fingerprint"]],
        }
    )


def test_promotion_explicit_review_append_only_and_idempotent(db):
    batch = sample_batch()
    stage_batch(db, batch, dry_run=False)
    db.commit()
    selection = review_for(batch)
    assert promote(db, selection, now=NOW) == {"recipes_added": 1, "prices_added": 1}
    assert not db.new and not db.dirty
    promote(db, selection, dry_run=False, now=NOW)
    db.commit()
    assert promote(db, selection, now=NOW) == {"recipes_added": 0, "prices_added": 0}
    assert db.scalar(select(ImportedRecipe)).recipe_id
    assert db.scalar(select(PriceObservation)).price_id
    # Source's false Vegan tag never enters the active recipe.
    assert {tag.name for tag in db.scalar(select(RecipeIngredient)).recipe.tags} == {"contains-egg"}
    changed = sample_batch()
    changed.recipes, _ = parse_meals([(URL, {"meals": [meal(strMeasure1="200g")]})], NOW)
    with pytest.raises(ValueError, match="re-curation"):
        stage_batch(db, changed, dry_run=False)


@pytest.mark.parametrize("source", ["maff", "hansik", "howtocook"])
@pytest.mark.parametrize("missing", [None, "license_url", "license_note"])
def test_new_asian_sources_preserve_credits_and_require_published_license_records(
    db, source, missing
):
    batch = sample_batch()
    record = batch.recipes[0]
    record["source"] = source
    record["license"] = {
        "name": "Published source policy",
        "url": "https://example.org/published-policy" if missing != "license_url" else "",
        "attribution": "Named source institution or contributors",
        "changes": "Source actions numbered; original expressions retained.",
    }
    stage_batch(db, Batch([record], [], {}), dry_run=False)
    db.commit()
    old = review_for(batch).recipes[0].model_dump()
    review = RecipeReview.model_validate(
        {
            **old,
            "source": source,
            "rights_review_note": "Published license URL and source attribution recorded."
            if missing != "license_note"
            else "",
        }
    )
    selection = Promotion(recipes=[review])
    if missing:
        with pytest.raises(ValueError, match="license"):
            promote(db, selection, dry_run=False, now=NOW)
        assert not db.new and not db.dirty
        return
    promote(db, selection, dry_run=False, now=NOW)
    db.commit()
    imported = db.scalar(select(ImportedRecipe))
    assert "Named source institution or contributors" in imported.recipe.instructions
    assert "https://example.org/published-policy" in imported.recipe.instructions
    assert imported.recipe.instructions.startswith(record["instructions"])
    credit = recipe_summary(imported.recipe).attribution
    assert credit is not None
    assert credit.source == source
    assert credit.license_url == record["license"]["url"]
    assert credit.credit == record["license"]["attribution"]
    assert promote(db, selection, now=NOW)["recipes_added"] == 0


@pytest.mark.parametrize(
    "change",
    [
        {"content_hash": "0" * 64},
        {"rights_reviewed": False},
        {"restrictions_reviewed": False},
        {"tags": []},
        {"tags": ["vegan", "contains-egg"]},
        {"tags": ["arbitrary-source-tag"]},
    ],
)
def test_promotion_fails_closed_on_missing_or_inconsistent_review(db, change):
    batch = sample_batch()
    stage_batch(db, batch, dry_run=False)
    db.commit()
    selection = review_for(batch)
    selection.recipes[0] = selection.recipes[0].model_copy(update=change)
    with pytest.raises(ValueError):
        promote(db, selection, dry_run=False, now=NOW)
    assert not db.new and not db.dirty


def test_stale_promotion_requires_explicit_flag(db):
    batch = sample_batch()
    batch.prices, _ = parse_prices("moa-trade", [trade(交易日期="114.01.01")], NOW)
    stage_batch(db, batch, dry_run=False)
    db.commit()
    with pytest.raises(ValueError, match="Stale"):
        promote(db, review_for(batch), now=NOW)
    assert promote(db, review_for(batch), now=NOW, allow_stale_prices=True)["prices_added"] == 1


def test_retail_beats_newer_wholesale_with_compatible_units():
    ingredient = Ingredient(name="carrot", normalized_name="carrot")
    item = RecipeIngredient(ingredient=ingredient, unit="g", quantity=Decimal("100"))
    for index, (kind, date, unit) in enumerate(
        [
            ("retail", "2026-10-01", "g"),
            ("wholesale", "2026-10-04", "g"),
            ("retail", "2026-10-05", "ml"),
            ("retail", "2026-10-02", "g"),
        ],
        1,
    ):
        ingredient.prices.append(
            IngredientPrice(
                id=index,
                quantity=Decimal("1000"),
                unit=unit,
                currency="TWD",
                estimated_price=Decimal("60"),
                observed_at=observation_date(date),
                observation=PriceObservation(kind=kind),
            )
        )
    assert reference_price(item, "TWD", now=NOW).id == 4
    ingredient.prices = ingredient.prices[1:2]
    assert reference_price(item, "TWD", now=NOW).id == 2


def test_compatible_price_intersection_is_not_name_only():
    batch = sample_batch()
    batch.prices, _ = parse_prices(
        "taichung", [{"市場名稱": "第二市場", "訪價日期": "115.10.4", "雞蛋": "60"}], NOW
    )
    assert batch.audit(NOW)["intersection"]["compatible_official_price_ingredients"] == 0


def test_source_failure_explicit_and_fetches_bounded_no_secret_in_provenance():
    calls = []

    def fake_fetch(url):
        calls.append(url)
        if "themealdb" in url:
            return {"meals": [meal()]} if url.endswith("=r") else {"meals": None}
        if "FarmTransData" in url:
            return [trade()]
        raise ValueError("Official source request failed (502)")

    batch, audit = fetch_batch("supporter_test", fetch=fake_fetch, now=NOW)
    assert len(calls) == 30
    assert len(batch.recipes) == 1 and len(batch.prices) == 1
    assert set(audit["failures"]) == {"wikibooks", "taichung", "moa-rice"}
    assert "supporter_test" not in batch.recipes[0]["source_url"]
    with pytest.raises(ValueError):
        fetch_json("https://arbitrary-retailer.example/prices")


def test_malformed_government_payload_and_duplicate_observations():
    with pytest.raises(ValueError):
        parse_prices("moa-trade", {"error": "unavailable"}, NOW)
    values, report = parse_prices("moa-trade", [trade(), trade(), None], NOW)
    assert len(values) == 1
    assert report["duplicate_observations"] == 1
    assert report["rejected_observations_or_rows"] == 1


def test_fetch_retry_redacts_key_and_has_timeout(monkeypatch):
    class Opener:
        calls = 0

        def open(self, request, timeout):
            assert timeout == 15
            self.calls += 1
            raise HTTPError(request.full_url, 502, "Failure with private_test_key", {}, None)

    opener = Opener()
    monkeypatch.setattr(cli, "build_opener", lambda *args: opener)
    monkeypatch.setattr(cli.time, "sleep", lambda delay: None)
    with pytest.raises(ValueError, match=r"failed \(502\)") as error:
        fetch_json("https://www.themealdb.com/api/json/v1/private_test_key/search.php?f=a")
    assert opener.calls == 2
    assert "private_test_key" not in str(error.value)


def test_fetch_decimal_and_response_size_bound(monkeypatch):
    class Opener:
        def open(self, request, timeout):
            return BytesIO(b'[{"price": 60.25}]')

    monkeypatch.setattr(cli, "build_opener", lambda *args: Opener())
    url = "https://data.moa.gov.tw/Service/OpenData/FromM/FarmTransData.aspx"
    assert fetch_json(url)[0]["price"] == Decimal("60.25")
    monkeypatch.setattr(cli, "MAX_BYTES", 10)
    with pytest.raises(ValueError, match="8MB bound"):
        fetch_json(url)


def test_bad_redirect_not_followed():
    with pytest.raises(ValueError, match="outside official"):
        cli.OfficialRedirect().redirect_request(None, None, 302, "", {}, "https://example.com/data")


def test_exact_repeated_ingredients_sum_and_precision_guard(db):
    batch = sample_batch()
    batch.recipes, _ = parse_meals(
        [(URL, {"meals": [meal(strIngredient3="Rice", strMeasure3="50g")]})], NOW
    )
    stage_batch(db, batch, dry_run=False)
    db.commit()
    promote(db, review_for(batch), dry_run=False, now=NOW)
    db.commit()
    requirements = db.scalars(select(RecipeIngredient)).all()
    assert {q.ingredient.normalized_name: q.quantity for q in requirements} == {
        "rice": Decimal("150"),
        "egg": Decimal("2"),
    }
    batch.recipes, _ = parse_meals(
        [(URL, {"meals": [meal(idMeal="12346", strMeasure1="1 oz")]})], NOW
    )
    stage_batch(db, batch, dry_run=False)
    db.commit()
    selection = review_for(batch)
    selection.recipes[0].external_id = "12346"
    with pytest.raises(ValueError, match="precision"):
        promote(db, selection, dry_run=False, now=NOW)
    assert not db.new and not db.dirty
