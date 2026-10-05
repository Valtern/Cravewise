"""Real official row shapes, offline and deterministic; no government calls in CI."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.data.ingestion.parsers import PRICE_URLS, parse_prices
from app.data.price_sync import derive_references, save_source, source_url, synchronize
from app.data.seed_catalog import load_catalog, seed_catalog
from app.models import DailyPriceReference, PriceObservation, PriceSourceRow
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe, price_basis, reference_price

NOW = datetime(2026, 10, 5, 12, tzinfo=UTC)


def retail(market="第二市場", price="60", **changes):
    return {"市場名稱": market, "訪價日期": "20261004", "胡蘿蔔": price, **changes}


def trade(**changes):
    return {
        "交易日期": "115.10.05",
        "市場名稱": "台北二",
        "市場代號": "104",
        "作物名稱": "胡蘿蔔-清洗",
        "作物代號": "SA9",
        "平均價": "50.10",
        "上價": "70",
        "下價": "30",
        "交易量": "1000",
        **changes,
    }


def rice(**changes):
    return {
        "CityName": "10017",
        "pt_date_day": "115.10.5",
        "pt_1japt_price": "51.33",
        "pt_2japt_price": "4633",
        **changes,
    }


def derived(source, rows):
    observations, _ = parse_prices(source, rows, NOW)
    return observations, derive_references(observations, NOW)[0]


def store(session, source, rows):
    observations, refs = derived(source, rows)
    return save_source(session, source, PRICE_URLS[source], {"rows": rows}, observations, refs, NOW)


@pytest.fixture
def engine(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'prices.db').as_posix()}")
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        seed_catalog(session, load_catalog())
    yield engine
    engine.dispose()


def test_multiple_markets_mean_once_ceiling_and_order_independence():
    rows = [retail("第二市場", "60.01"), retail("南屯市場", "60.02"), retail("第三市場", "60.03")]
    observations, refs = derived("taichung", rows)
    assert len(observations) == 3 and len(refs) == 1
    data = refs[0]["data"]
    assert data["sample_count"] == 3 and data["native_price_sum"] == "180.06"
    assert data["rounded_price"] == "10.01"  # mean 60.02 / 600g * 100g
    assert data["reference_quantity"] == "100"
    assert refs == derived("taichung", list(reversed(rows)))[1]
    assert len(data["observation_fingerprints"]) == len(data["raw_row_hashes"]) == 3


def test_decimal_exact_boundary_is_not_rounded_twice():
    _, refs = derived("taichung", [retail("A", "0.01"), retail("B", "0.11")])
    assert refs[0]["data"]["rounded_price"] == "0.01"  # exact 0.06 / 6
    _, refs = derived("taichung", [retail("A", "0.01"), retail("B", "0.12")])
    assert refs[0]["data"]["rounded_price"] == "0.02"


@pytest.mark.parametrize("price", ["0", "-1", "", None, "n/a", "NaN", "Infinity", "1.001"])
def test_unavailable_or_unrepresentable_values_never_derive(price):
    observations, report = parse_prices("taichung", [retail(price=price)], NOW)
    assert observations == []
    assert report["rejected_observations_or_rows"] == 1


def test_stopped_market_and_missing_or_invalid_dates():
    rows = [
        retail(),
        retail("(停)建國市場", "1000"),
        retail("X", 訪價日期="20260230"),
        retail("X", 訪價日期="20261006"),
        retail("", "60"),
    ]
    values, report = parse_prices("taichung", rows, NOW)
    assert len(values) == 1 and report["rejected_observations_or_rows"] == 4
    assert "explicitly stopped market" in report["rejections"]


@pytest.mark.parametrize(
    "changes",
    [
        {"作物代號": "rest", "作物名稱": "休市"},
        {"交易量": "0"},
        {"平均價": "900", "上價": "70"},
        {"下價": "80"},
        {"上價": "NaN"},
    ],
)
def test_trade_uses_published_evidence_to_filter_unusable_quotes(changes):
    observations, report = parse_prices("moa-trade", [trade(**changes)], NOW)
    assert observations == [] and report["rejected_observations_or_rows"] == 1


def test_real_variation_is_not_trimmed_by_an_arbitrary_threshold():
    _, refs = derived("taichung", [retail("A", "1"), retail("B", "1000")])
    assert refs[0]["data"]["sample_count"] == 2
    assert refs[0]["data"]["rounded_price"] == "83.42"


def test_duplicates_and_conflicting_quotes():
    rows = [retail(), retail(), retail("B", "60")]
    values, report = parse_prices("taichung", rows, NOW)
    refs, excluded = derive_references(values, NOW)
    assert report["duplicate_observations"] == 1 and refs[0]["data"]["sample_count"] == 2
    values, _ = parse_prices("taichung", [retail(), retail(price="90"), retail("B", "30")], NOW)
    refs, excluded = derive_references(values, NOW)
    assert refs[0]["data"]["rounded_price"] == "5.00"
    assert excluded["derivation_exclusions"]["conflicting same-market/product/date quotes"] == 2


def test_retail_wholesale_and_dates_never_blend():
    _, refs = derived("moa-rice", [rice(), rice(CityName="10018", pt_1japt_price="50.01")])
    assert len(refs) == 2
    assert {r["data"]["kind"]: r["data"]["rounded_price"] for r in refs} == {
        "retail": "5.07",
        "wholesale": "4.64",
    }
    _, refs = derived("taichung", [retail(), retail("B", 訪價日期="20261003")])
    assert len(refs) == 2


def test_raw_rows_keep_invalid_unmapped_data_and_reruns_are_idempotent(engine):
    rows = [retail(), retail(), retail("X", "0", 未映射="50"), retail("(停)市場")]
    with Session(engine) as session, session.begin():
        first = store(session, "taichung", rows)
    with Session(engine) as session, session.begin():
        second = store(session, "taichung", list(reversed(rows)))
        assert first["raw_rows_added"] == 3 and first["observations_added"] == 1
        assert first["references_added"] == 1
        assert (
            second["raw_rows_added"]
            == second["observations_added"]
            == second["references_added"]
            == 0
        )
        assert second["references_activated"] == 0
        assert session.scalar(select(func.count()).select_from(PriceSourceRow)) == 3
        assert any(
            row.data.get("未映射") == "50" for row in session.scalars(select(PriceSourceRow))
        )


def test_corrected_complete_snapshot_replaces_mean_not_union_and_keeps_audit(engine):
    with Session(engine) as session, session.begin():
        store(session, "taichung", [retail("A", "60"), retail("B", "90")])
    with Session(engine) as session, session.begin():
        # A changed to 30: recompute 30+90, never average old 60 as a third market.
        store(session, "taichung", [retail("A", "30"), retail("B", "90")])
        refs = list(session.scalars(select(DailyPriceReference)))
        assert len(refs) == 2 and sum(r.is_current for r in refs) == 1
        current = next(r for r in refs if r.is_current)
        assert current.data["rounded_price"] == "10.00"
        assert session.scalar(select(func.count()).select_from(PriceObservation)) == 3
        assert session.scalar(select(func.count()).select_from(PriceSourceRow)) == 3
        carrot = next(
            item
            for recipe in list_recipe_candidates(session)
            for item in recipe.ingredients
            if item.ingredient.normalized_name == "carrot"
        )
        assert all(
            p.daily_reference is None or p.daily_reference.is_current
            for p in carrot.ingredient.prices
        )
        assert reference_price(carrot, "TWD", now=NOW).daily_reference is current


def test_unrelated_column_change_does_not_duplicate_derived_reference(engine):
    with Session(engine) as session, session.begin():
        store(session, "taichung", [retail(未映射="10")])
    with Session(engine) as session, session.begin():
        outcome = store(session, "taichung", [retail(未映射="20")])
        assert outcome["raw_rows_added"] == 1
        assert outcome["observations_added"] == outcome["references_added"] == 0


def test_newest_compatible_retail_then_wholesale_then_fallback_and_staleness(engine):
    with Session(engine) as session, session.begin():
        store(session, "taichung", [retail(price="60", 雞蛋="60")])
        store(session, "moa-trade", [trade()])
        items = [i for r in list_recipe_candidates(session) for i in r.ingredients]
        carrot = next(i for i in items if i.ingredient.normalized_name == "carrot")
        egg = next(i for i in items if i.ingredient.normalized_name == "egg")
        assert reference_price(carrot, "TWD", now=NOW).daily_reference.kind == "retail"
        assert price_basis(reference_price(egg, "TWD", now=NOW)) == "legacy_fallback"  # g != piece
        retail_price = reference_price(carrot, "TWD", now=NOW)
        retail_price.daily_reference.is_current = False
        assert reference_price(carrot, "TWD", now=NOW).daily_reference.kind == "wholesale"
        assert (
            price_basis(reference_price(carrot, "TWD", now=NOW + timedelta(days=31)))
            == "legacy_fallback"
        )
        # No per-request network work: evaluation uses only the loaded catalog.
        recipe = next(
            r
            for r in list_recipe_candidates(session)
            if any(i.ingredient.normalized_name == "carrot" for i in r.ingredients)
        )
        response = evaluate_recipe(recipe, MealSearchConstraints(budget=Decimal("1000")))
        assert response is not None
        assert all(
            line.pricing.source and line.pricing.price_id for line in response.missing_ingredients
        )


def test_partial_source_failure_commits_other_source_without_erasing_old_prices(engine):
    def fetch(url):
        if "taichung" in url:
            raise ValueError("HTTP 503")
        if "Riceprice" in url:
            return [rice()]
        return [trade()]

    with Session(engine) as session, session.begin():
        store(session, "taichung", [retail()])
    before = None
    with Session(engine) as session:
        before = session.scalar(
            select(DailyPriceReference.fingerprint).where(DailyPriceReference.source == "taichung")
        )
    report = synchronize(fetch=fetch, session_factory=lambda: Session(engine), now=NOW)
    assert set(report["failures"]) == {"taichung"}
    assert report["sources"]["moa-trade"]["database"]["references_added"] == 1
    with Session(engine) as session:
        assert (
            session.scalar(
                select(DailyPriceReference.fingerprint).where(
                    DailyPriceReference.source == "taichung"
                )
            )
            == before
        )


def test_incomplete_fetch_cannot_activate_arbitrary_partial_average(engine):
    rows = [trade(市場名稱=f"市場{i}", 市場代號=str(i)) for i in range(1000)]
    report = synchronize(
        fetch=lambda _: rows,
        session_factory=lambda: Session(engine),
        now=NOW,
        sources=("moa-trade",),
        pages=1,
    )
    outcome = report["sources"]["moa-trade"]
    assert not outcome["complete"] and outcome["daily_references_produced"] == 0
    assert outcome["database"]["observations_added"] == 1000
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(DailyPriceReference)) == 0


def test_older_and_failed_refetch_never_roll_back_newer_reference(engine):
    with Session(engine) as session, session.begin():
        store(session, "taichung", [retail(訪價日期="20261005")])
    with Session(engine) as session, session.begin():
        store(session, "taichung", [retail(訪價日期="20261004", price="100")])
        store(session, "taichung", [retail(訪價日期="20261005", price="0")])
        current = session.scalar(select(DailyPriceReference).where(DailyPriceReference.is_current))
        assert current.data["day"] == "2026-10-05" and current.data["rounded_price"] == "10.00"


def test_moa_window_is_bounded_to_four_taiwan_dates():
    query = parse_qs(urlsplit(source_url("moa-trade", datetime(2026, 10, 4, 18, tzinfo=UTC))).query)
    assert query["StartDate"] == ["115.10.02"] and query["EndDate"] == ["115.10.05"]


def test_customer_recommendations_never_fetch_external_prices(catalog_client, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("A customer recommendation requested an external price")

    monkeypatch.setattr("app.data.ingestion.cli.fetch_json", forbidden)
    monkeypatch.setattr("app.data.ingestion.cli.build_opener", forbidden)
    monkeypatch.setattr("app.data.price_sync.fetch_json", forbidden)
    response = catalog_client.post("/api/v1/recommendations", json={"budget": "1000"})
    assert response.status_code == 200
    assert (
        response.json()["recommendations"][0]["missing_ingredients"][0]["pricing"]["basis"]
        == "legacy_fallback"
    )
