"""Offline representative revisions and government responses; no live API calls."""

from datetime import UTC, datetime
from decimal import Decimal
from urllib.error import HTTPError

import pytest
from sqlalchemy import select
from test_ingestion import meal, trade

from app.data.ingestion import cli
from app.data.ingestion.mappings import CANONICAL
from app.data.ingestion.normalize import ingredient_alias, normalize_measure
from app.data.ingestion.parsers import PRICE_URLS, Batch, parse_meals, parse_prices
from app.data.ingestion.storage import Promotion, promote, stage_batch
from app.data.ingestion.wikibooks import ingredient_line, parse_wikibooks, revision_url
from app.models import ImportedRecipe, Recipe

pytest_plugins = ["test_ingestion"]

NOW = datetime(2026, 10, 5, tzinfo=UTC)
URL = revision_url(("Cookbook:Rice with eggs",))
TEXT = """{{recipe}}
==Ingredients==
* 100 g [[Cookbook:Rice|rice]]
* 2 [[Cookbook:Egg|eggs]]
==Procedure==
# Cook the rice.
# Cook the eggs and serve.
"""


def wiki(text=TEXT, **changes):
    return {
        "query": {
            "rightsinfo": {
                "text": "Creative Commons Attribution-ShareAlike",
                "url": "https://creativecommons.org/licenses/by-sa/4.0/",
            },
            "pages": [
                {
                    "pageid": 12345,
                    "title": "Cookbook:Rice with eggs",
                    "revisions": [
                        {
                            "revid": 77,
                            "timestamp": "2026-10-04T10:00:00Z",
                            "slots": {"main": {"contentmodel": "wikitext", "content": text}},
                        }
                    ],
                    **changes,
                }
            ],
        }
    }


@pytest.mark.parametrize(
    ("measure", "canonical", "amount", "unit"),
    [
        ("2 chopped", "onion", "2", "piece"),
        ("100 grams, finely chopped", "carrot", "100", "g"),
        ("1 kilogram", "plain flour", "1000", "g"),
        ("2 cloves", "garlic", "2", "piece"),
        ("1 metric tablespoon", "olive oil", "15", "ml"),
        ("2 metric teaspoons", "olive oil", "10", "ml"),
        ("1 us cup", "milk", "236.5882365", "ml"),
        ("1 metric cup", "rice", "250", "ml"),  # volume stays volume, even for solids
    ],
)
def test_deliberate_exact_units_and_counts(measure, canonical, amount, unit):
    assert normalize_measure(measure, canonical) == (Decimal(amount), unit)


@pytest.mark.parametrize(
    ("measure", "canonical"),
    [
        ("1", "garlic"),
        ("2", "rice"),
        ("1 chopped", "rice"),
        ("1/2", "onion"),
        ("1 cup", "rice"),
        ("1 tablespoon", "olive oil"),
        ("1 tbs", "olive oil"),
        ("1 tsp", "salt"),
        ("1 heaped metric tbsp", "sugar"),
        ("pinch", "salt"),
        ("to taste", "salt"),
        ("1 packet", "plain flour"),
    ],
)
def test_ambiguity_is_not_guessed(measure, canonical):
    with pytest.raises(ValueError):
        normalize_measure(measure, canonical)


def test_explicit_aliases_preserve_distinctions_and_tags():
    assert ingredient_alias("Extra Virgin Olive Oil") == "olive oil"
    assert ingredient_alias("All-purpose flour") == "plain flour"
    assert CANONICAL["plain flour"]["tags"] == ["contains-gluten"]
    assert ingredient_alias("tomato paste") != ingredient_alias("tomato puree")
    assert ingredient_alias("Flour") is None
    assert ingredient_alias("Pepper") is None
    assert ingredient_alias("Coriander") is None
    assert ingredient_alias("cornflour") is None


def test_wikibooks_provenance_revision_license_and_original_lines():
    recipes, report = parse_wikibooks(wiki(), NOW, URL)
    recipe = recipes[0]
    assert recipe["source"] == "wikibooks" and recipe["external_id"] == "12345"
    assert recipe["revision_id"] == "77" and recipe["original_wikitext"] == TEXT
    assert recipe["ingredients"][0]["original_line"] == "* 100 g [[Cookbook:Rice|rice]]"
    assert recipe["license"]["site_rights"]["url"].endswith("/by-sa/4.0/")
    assert recipe["license"]["status"] == "pending-rights-review"
    assert not recipe["license"]["images_copied"]
    assert report["normalizable"] == 1 and report["canonical_ingredients_mapped"] == 2
    refetch, _ = parse_wikibooks(wiki(), datetime(2026, 10, 6, tzinfo=UTC), URL)
    assert refetch[0]["content_hash"] == recipe["content_hash"]


def test_wikibooks_does_not_drop_unsupported_content_or_quantities():
    text = TEXT.replace(
        "* 100 g [[Cookbook:Rice|rice]]", "* 1 cup rice\n* salt to taste\n{{ingredient list}}"
    )
    recipes, report = parse_wikibooks(wiki(text), NOW, URL)
    assert report["quarantined"] == 1 and report["unsupported_measure_occurrences"] == 2
    assert any("unparsed ingredient" in issue for issue in recipes[0]["issues"])
    assert "{{ingredient list}}" in recipes[0]["original_wikitext"]


def test_bounded_missing_and_invalid_wiki_pages():
    assert parse_wikibooks(wiki(missing=True), NOW, URL)[1]["missing_pages"] == [
        "Cookbook:Rice with eggs"
    ]
    with pytest.raises(ValueError):
        revision_url(tuple(["Cookbook:One"] * 21))
    with pytest.raises(ValueError):
        revision_url(("User:Example",))
    with pytest.raises(ValueError):
        parse_wikibooks({"error": {"code": "maxlag"}}, NOW, URL)


def test_same_name_and_id_across_sources_remain_separate_and_idempotent(db):
    meals, _ = parse_meals([("https://www.themealdb.com/example", {"meals": [meal()]})], NOW)
    books, _ = parse_wikibooks(wiki(), NOW, URL)
    batch = Batch(recipes=meals + books)
    stage_batch(db, batch, dry_run=False)
    db.commit()
    assert {r.source for r in db.scalars(select(ImportedRecipe))} == {"themealdb", "wikibooks"}
    assert stage_batch(db, batch)["unchanged"] == 2
    reviews = [
        {
            "source": r["source"],
            "external_id": r["external_id"],
            "content_hash": r["content_hash"],
            "servings": 2,
            "prep_minutes": 20,
            "tags": ["contains-egg"],
            "restrictions_reviewed": True,
            "rights_reviewed": True,
            "rights_review_note": "CC BY-SA 4.0 reviewed; retain attribution and share-alike text.",
        }
        for r in batch.recipes
    ]
    promote(db, Promotion.model_validate({"recipes": reviews}), dry_run=False, now=NOW)
    db.commit()
    assert len(db.scalars(select(Recipe)).all()) == 2
    assert all(r.data["curation"]["rights_reviewed"] for r in db.scalars(select(ImportedRecipe)))


def test_wiki_rights_review_note_required_before_mutation(db):
    recipes, _ = parse_wikibooks(wiki(), NOW, URL)
    stage_batch(db, Batch(recipes=recipes), dry_run=False)
    db.commit()
    review = {
        "source": "wikibooks",
        "external_id": "12345",
        "content_hash": recipes[0]["content_hash"],
        "servings": 2,
        "prep_minutes": 10,
        "tags": ["contains-egg"],
        "rights_reviewed": True,
        "restrictions_reviewed": True,
    }
    with pytest.raises(ValueError, match="recorded license and attribution note"):
        promote(db, Promotion.model_validate({"recipes": [review]}), dry_run=False, now=NOW)
    assert not db.new and not db.dirty


def test_ranked_queue_and_price_coverage_do_not_confuse_source_or_unit():
    recipes, report = parse_wikibooks(wiki(), NOW, URL)
    partial, _ = parse_meals([("url", {"meals": [meal(strMeasure1="1 cup")]})], NOW)
    prices, _ = parse_prices(
        "taichung", [{"市場名稱": "第二市場", "訪價日期": "115.10.4", "雞蛋": "60"}], NOW
    )
    audit = Batch(recipes + partial, prices, {"wikibooks": report}).audit(NOW)
    assert audit["curation_queue"][0]["source"] == "wikibooks"
    assert audit["combined_recipes"]["fully_normalizable"] == 1
    assert audit["combined_recipes"]["near_candidates"] == 1
    assert audit["intersection"]["compatible_official_price_ingredients"] == 0
    assert audit["intersection"]["fully_priced_recipes"] is None


def test_partial_page_failure_preserves_observations_and_blocks_complete_claim():
    calls = []

    def fetch(url):
        calls.append(url)
        if "%24skip=1000" in url:
            raise ValueError("Official source request failed (503)")
        return [trade()] * 1000

    batch, audit = cli.fetch_batch("1", sources=("moa-trade",), fetch=fetch, now=NOW)
    assert len(calls) == 2 and len(batch.prices) == 1
    assert audit["failures"] and audit["sources"]["moa-trade"]["truncated"]
    assert audit["intersection"]["fully_priced_recipes"] is None


def test_price_pagination_and_override_are_bounded_and_traceable():
    calls = []

    def fetch(url):
        calls.append(url)
        return [trade()] * 1000 if "%24skip=0" in url else [trade(平均價="62")]

    override = (
        "https://data.moa.gov.tw/Service/OpenData/FromM/FarmTransData.aspx?StartDate=115.10.01"
    )
    batch, audit = cli.fetch_batch(
        "1", sources=("moa-trade",), fetch=fetch, now=NOW, price_urls={"moa-trade": override}
    )
    assert len(calls) == 2 and len(batch.prices) == 2
    assert all(p["source_url"] == override for p in batch.prices)
    assert not audit["sources"]["moa-trade"]["truncated"]
    assert "StartDate=115.10.01" in calls[1]


def test_http_does_not_retry_permanent_errors_or_leak_urls(monkeypatch):
    calls = []

    class Opener:
        def open(self, request, timeout):
            calls.append(timeout)
            assert request.headers["Accept"] == "application/json"
            raise HTTPError(request.full_url, 404, "sensitive URL", {}, None)

    monkeypatch.setattr(cli, "build_opener", lambda *a: Opener())
    with pytest.raises(ValueError, match=r"failed \(404\)"):
        cli.fetch_json(PRICE_URLS["moa-rice"], timeout=5)
    assert calls == [5]


def test_runtime_recommendations_never_fetch_external_sources(catalog_client, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Runtime recommendation called ingestion")

    monkeypatch.setattr(cli, "fetch_json", forbidden)
    monkeypatch.setattr(cli, "fetch_batch", forbidden)
    response = catalog_client.post("/api/v1/recommendations", json={"budget": 1000, "limit": 10})
    assert response.status_code == 200 and response.json()["recommendations"]


def test_authored_metric_alternatives_and_simple_templates_preserve_raw_line():
    line = "* 1 [[Cookbook:Cup|cup]] (240 [[Cookbook:Gram|g]]) white granulated sugar"
    item = ingredient_line(line)
    assert (item["quantity"], item["unit"], item["canonical"]) == ("240", "g", "sugar")
    assert item["measure_rule"] == "source-explicit-SI-alternative"
    assert item["original_line"] == line
    item = ingredient_line("* {{convert|100|g|oz}} {{cb|sugar}}")
    assert item["quantity"] == "100" and item["canonical"] == "sugar"
    assert normalize_measure("1½ kg", "rice") == (Decimal("1500.0"), "g")
    item = ingredient_line("* ½ litre milk")
    assert item["quantity"] == "500.0" and item["unit"] == "ml"
    # Approximate/ranged source alternatives are not precise quantities.
    assert not ingredient_line("* 1 cup (~150 g) rice").get("quantity")
    assert not ingredient_line("* 1 cup (100–150 g) rice").get("quantity")
