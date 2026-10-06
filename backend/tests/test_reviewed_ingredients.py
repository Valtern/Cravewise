"""Reviewed pantry/source identity boundaries, with no network or database writes."""

import json
from datetime import UTC, datetime

import pytest

from app.data.ingestion.mappings import (
    CANONICAL,
    MOA_PRODUCTS,
    REJECTED_PRICE_PRODUCTS,
    REVIEWED_INGREDIENTS,
    TAICHUNG_PRODUCTS,
)
from app.data.ingestion.normalize import ingredient_alias
from app.data.ingestion.parsers import parse_prices
from app.data.seed_catalog import FIXTURE_DIR

NOW = datetime(2026, 10, 6, tzinfo=UTC)


def trade(product):
    return {
        "交易日期": "115.10.05",
        "作物名稱": product,
        "作物代號": "test-reviewed",
        "市場名稱": "台北一",
        "市場代號": "109",
        "平均價": "60.00",
        "交易量": "1000",
    }


@pytest.mark.parametrize(
    ("product", "canonical"),
    [
        ("蘋果-富士進口", "apple"),
        ("辣椒-紅小", "chili"),
        ("薑-老薑", "ginger"),
        ("敏豆-醜豆", "green bean"),
        ("萵苣菜-蘿美", "lettuce"),
        ("洋菇", "mushroom"),
        ("巴西利", "parsley"),
        ("南瓜-木瓜形", "pumpkin"),
        ("菠菜-角葉", "spinach"),
        ("甘薯-臺農66號", "sweet potato"),
        ("番茄-牛番茄", "tomato"),
        ("九層塔", "taiwanese basil"),
        ("毛豆-豆仁", "edamame"),
    ],
)
def test_reviewed_aliases_preserve_original_product_and_published_mass(product, canonical):
    rows, report = parse_prices("moa-trade", [trade(product)], NOW)
    assert report["mapped_records"] == 1
    assert len(rows) == 1
    assert rows[0]["canonical"] == canonical
    assert rows[0]["original_product"] == product
    assert rows[0]["quantity"] == "1000"
    assert rows[0]["source_quantity"] == "1"
    assert rows[0]["source_unit"] == "kg"
    assert rows[0]["price"] == "60.00"
    assert rows[0]["kind"] == "wholesale"


@pytest.mark.parametrize("product", tuple(REJECTED_PRICE_PRODUCTS["moa-trade"]))
def test_reviewed_rejections_never_become_observations(product):
    rows, report = parse_prices("moa-trade", [trade(product)], NOW)
    assert rows == []
    assert report["mapped_observations"] == 0
    assert product not in MOA_PRODUCTS


def test_culinary_variants_share_identity_without_crossing_food_boundaries():
    assert MOA_PRODUCTS["敏豆-白豆"] == MOA_PRODUCTS["敏豆-醜豆"] == "green bean"
    assert MOA_PRODUCTS["菠菜-圓葉"] == MOA_PRODUCTS["菠菜-角葉"] == "spinach"
    assert MOA_PRODUCTS["甘薯-臺農57號"] == MOA_PRODUCTS["甘薯-臺農66號"] == "sweet potato"
    assert MOA_PRODUCTS["杏鮑菇"] == "king oyster mushroom"
    assert MOA_PRODUCTS["杏鮑菇"] != MOA_PRODUCTS["洋菇"]
    assert MOA_PRODUCTS["九層塔"] != "basil"
    assert "薑-薑黃" not in MOA_PRODUCTS
    assert "毛豆-豆莢" not in MOA_PRODUCTS
    assert "小番茄-玉女" not in MOA_PRODUCTS


def test_new_identities_are_reviewed_without_altering_the_synthetic_fixture():
    original = json.loads((FIXTURE_DIR / "ingredients.json").read_text(encoding="utf-8"))
    original_names = {item["name"] for item in original}
    reviewed_names = [item["name"] for item in REVIEWED_INGREDIENTS]
    assert len(original) == 74
    assert len(reviewed_names) == len(set(reviewed_names))
    assert original_names.isdisjoint(reviewed_names)
    assert {"bok choy", "napa cabbage", "edamame", "taiwanese basil"} <= set(reviewed_names)
    for item in REVIEWED_INGREDIENTS:
        assert item["unit"] in {"g", "ml", "piece"}
        assert item["source_evidence"] and item["review_note"] and item["reviewed_at"]
        assert item["name"] == item["name"].lower()
        assert ingredient_alias(item["name"]) == item["name"]
    assert CANONICAL["edamame"]["tags"] == ["contains-soy"]
    assert "contains-seafood" not in CANONICAL["king oyster mushroom"]["tags"]


def test_new_retail_product_identification_is_explicit_and_independent():
    payload = [
        {
            "訪價日期": "115.10.05",
            "市場名稱": "第一市場",
            "青江白菜": "36.00",
            "結球白菜(山東白)": "42.00",
            "檸檬": "60.00",
            "虱目魚": "90.00",
        }
    ]
    rows, report = parse_prices("taichung", payload, NOW)
    assert {(item["canonical"], item["quantity"]) for item in rows} == {
        ("bok choy", "600"),
        ("napa cabbage", "600"),
        ("lemon", "600"),
    }
    assert report["unmapped_products"]["虱目魚"] == 1
    assert "虱目魚" not in TAICHUNG_PRODUCTS


def test_unreviewed_strings_do_not_inherit_a_nearby_reviewed_name():
    rows, report = parse_prices(
        "moa-trade", [trade("菠菜-unknown"), trade("毛豆-加工品"), trade("薑-薑黃")], NOW
    )
    assert rows == []
    assert report["mapped_observations"] == 0
    assert ingredient_alias("basil variety unspecified") is None
