import json
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, localcontext
from unittest.mock import patch

import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.data.retail_web_audit import SNAPSHOT, catalog_impact, main, normalize, replay
from app.models import IngredientPrice
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_meals

DAY = date(2026, 10, 7)


@pytest.fixture
def snapshot():
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def test_pinned_research_replay_never_claims_activation(snapshot):
    result = replay(snapshot, as_of=DAY)
    assert result == replay(snapshot, as_of=DAY)
    assert result["activation_ready"] is False
    assert result["operational_references"] == []
    assert len(result["records"]) == 12
    assert all(not row["activation_ready"] for row in result["records"])
    refs = {r["canonical"]: r for r in result["hypothetical_references"]}
    assert set(refs) == {"sugar", "butter", "plain flour", "milk", "cream"}
    assert refs["plain flour"]["selected_product"] == "cfbs-2756"
    assert refs["cream"]["regular_price"] == "240"
    assert refs["milk"]["regular_price"] == "65"
    assert sum(len(r["supporting_products"]) for r in refs.values()) == 7
    assert all(r["research_only"] for r in refs.values())


def test_regular_price_exact_packages_and_permutation(snapshot):
    # A sale never replaces a separately recorded regular price.
    row = snapshot["products"][0]
    row["promotional_price"] = "1"
    before = replay(snapshot, as_of=DAY)
    snapshot["products"].reverse()
    after = replay(snapshot, as_of=DAY)
    assert before["hypothetical_references"] == after["hypothetical_references"]
    sugar = next(r for r in after["hypothetical_references"] if r["canonical"] == "sugar")
    assert (sugar["regular_price"], sugar["package_quantity"]) == ("44", "1000")
    row = {
        "package_unit": "L",
        "package_quantity": "0.936",
        "regular_price": "93",
        "currency": "TWD",
    }
    with localcontext() as context:
        context.prec = 3
        assert normalize(row) == ("ml", Decimal("936.000"), Decimal("93"))


@pytest.mark.parametrize(
    "field,value",
    [
        ("package_unit", "piece"),
        ("package_unit", "lb"),
        ("package_quantity", None),
        ("package_quantity", 1.1),
        ("package_quantity", "0"),
        ("package_quantity", "-1"),
        ("package_quantity", "Infinity"),
        ("regular_price", None),
        ("regular_price", 44.01),
        ("regular_price", "NaN"),
        ("regular_price", "-1"),
        ("regular_price", "0"),
        ("currency", "USD"),
    ],
)
def test_malformed_or_promotion_only_package_cannot_enter_preview(snapshot, field, value):
    snapshot["products"][0][field] = value
    result = replay(snapshot, as_of=DAY)
    assert "sugar" not in {r["canonical"] for r in result["hypothetical_references"]}
    row = next(r for r in result["records"] if r["id"] == "cfbs-1376")
    assert "package_or_regular_price_unresolved" in row["quarantine_reasons"]
    assert result["operational_references"] == []


def test_incompatible_premium_and_unavailable_products_do_not_distort_reference(snapshot):
    premium = deepcopy(snapshot["products"][1])
    premium.update(id="premium-butter", population="premium", regular_price="3000")
    snapshot["products"].append(premium)
    result = replay(snapshot, as_of=DAY)
    butter = next(r for r in result["hypothetical_references"] if r["canonical"] == "butter")
    assert butter["regular_price"] == "460"
    assert butter["supporting_products"] == ["cfbs-1814"]
    rows = {r["id"]: r for r in result["records"]}
    assert "identity_incompatible" in rows["cfbs-3887"]["quarantine_reasons"]
    assert "availability_unresolved" in rows["cfbs-2346"]["quarantine_reasons"]
    assert "nonordinary_population" in rows["premium-butter"]["quarantine_reasons"]
    assert (
        "outside_manual_research_preview_scope" in rows["uni-1474001600101"]["quarantine_reasons"]
    )


def test_age_horizon_boundaries_and_future_dates(snapshot):
    assert len(replay(snapshot, as_of=DAY + timedelta(days=90))["hypothetical_references"]) == 5
    assert replay(snapshot, as_of=DAY + timedelta(days=91))["hypothetical_references"] == []
    assert replay(snapshot, as_of=DAY - timedelta(days=1))["hypothetical_references"] == []
    assert [
        len(replay(snapshot, as_of=DAY, max_age_days=n)["hypothetical_references"])
        for n in (30, 90, 180)
    ] == [5, 5, 5]
    with pytest.raises(ValueError):
        replay(snapshot, as_of=DAY, max_age_days=-1)


def test_schema_or_duplicate_receipt_fails_closed(snapshot):
    snapshot["products"].append(deepcopy(snapshot["products"][0]))
    with pytest.raises(ValueError, match="Duplicate"):
        replay(snapshot, as_of=DAY)
    snapshot["schema"] = "unknown"
    with pytest.raises(ValueError, match="schema"):
        replay(snapshot, as_of=DAY)


def test_offline_cli_emits_portable_json_without_http_or_database(
    snapshot, tmp_path, monkeypatch, capsys
):
    snapshot["products"][0]["id"] = "中文-product"
    path = tmp_path / "facts.json"
    path.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["audit", "--snapshot", str(path), "--as-of", "2026-10-07"])
    with (
        patch("urllib.request.urlopen", side_effect=AssertionError("HTTP forbidden")),
        patch("app.core.database.engine_for_url", side_effect=AssertionError("DB forbidden")),
    ):
        main()
    output = capsys.readouterr().out
    assert output.isascii()
    assert "中文-product" in {row["id"] for row in json.loads(output)["records"]}


def test_readonly_projection_and_source_failure_leave_recommendations_unchanged(
    snapshot, seeded_engine
):
    statements = []

    def readonly(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)
        assert statement.lstrip().upper().startswith(("SELECT", "PRAGMA"))

    event.listen(seeded_engine, "before_cursor_execute", readonly)
    try:
        with (
            Session(seeded_engine) as session,
            patch("urllib.request.urlopen", side_effect=AssertionError("HTTP forbidden")) as http,
        ):
            original = [
                (p.id, p.quantity, p.estimated_price, p.source)
                for p in session.scalars(select(IngredientPrice))
            ]
            constraints = MealSearchConstraints(budget=10000, limit=100)
            before = recommend_meals(session, constraints)
            previews = replay(snapshot, as_of=DAY)["hypothetical_references"]
            now = datetime(2026, 10, 7, tzinfo=UTC)
            impact = catalog_impact(session, previews, now=now)
            assert impact == catalog_impact(session, previews, now=now)
            assert impact["hypothetical_recipes_gaining_quantified_evidence"] > 0
            assert impact["canonical"]["hypothetical"]["hypothetical_retail_web"] == 4
            # Failed/malformed refresh gives no sugar preview and writes nothing.
            snapshot["products"][0]["regular_price"] = None
            failed = replay(snapshot, as_of=DAY)
            catalog_impact(session, failed["hypothetical_references"], now=now)
            assert before == recommend_meals(session, constraints)
            assert original == [
                (p.id, p.quantity, p.estimated_price, p.source)
                for p in session.scalars(select(IngredientPrice))
            ]
            assert not session.new and not session.dirty and not session.deleted
            http.assert_not_called()
            assert statements
    finally:
        event.remove(seeded_engine, "before_cursor_execute", readonly)
