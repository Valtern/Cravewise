from decimal import Decimal

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.recipe_quality import recipe_quality
from app.data.ingestion.parsers import digest
from app.models import IngredientPrice, Recipe
from research.everyday_sources.replay import load_bundle, promote_everyday_sources


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"])
def test_release_pins_accept_lf_and_crlf_checkouts(monkeypatch, ending):
    from pathlib import Path

    from app.data.promote_culinary_catalog import release_inputs

    original = Path.read_bytes

    def checkout_bytes(path):
        data = original(path)
        if path.name in {
            "everyday_catalog.json",
            "phase1_evidence_repairs.json",
            "phase1_catalog_safety.json",
            "feasibility-safety-927.json",
        }:
            return data.replace(b"\r\n", b"\n").replace(b"\n", ending)
        return data

    monkeypatch.setattr(Path, "read_bytes", checkout_bytes)
    baseline, final = release_inputs()
    assert (len(baseline["recipes"]), len(final["recipes"])) == (888, 927)


def test_held_release_cannot_be_activated(db, monkeypatch):
    import app.data.promote_culinary_catalog as operator

    monkeypatch.setattr(operator, "RELEASE_READY", False)
    with pytest.raises(ValueError, match="release is on hold"):
        operator.activate(db, dry_run=False)


def test_release_rejects_modified_manifest(monkeypatch):
    from pathlib import Path

    from app.data.promote_culinary_catalog import release_inputs

    original = Path.read_bytes

    def modified(path):
        data = original(path)
        return data + b" " if path.name == "everyday_catalog.json" else data

    monkeypatch.setattr(Path, "read_bytes", modified)
    with pytest.raises(ValueError, match="Frozen release input changed"):
        release_inputs()


def test_source_bundle_promotes_with_bound_evidence(db):
    bundle = load_bundle()
    records = bundle["recipes"]
    assert records
    assert len({r["quality"]["dish_key"] for r in records}) == len(records)
    assert len({(r["data"]["source"], r["data"]["external_id"]) for r in records}) == len(records)
    for record in records:
        data = record["data"]
        source_hash = data["content_hash"]
        assert (
            digest({key: val for key, val in data.items() if key != "content_hash"}) == source_hash
        )
        assert source_hash == record["review"]["content_hash"] == record["quality"]["content_hash"]
        assert data["revision_url"] and data["original_source"]["sha256"]
        assert data["license"]["url"] and data["license"]["history_url"]
        assert all(
            item["original"] and Decimal(item["quantity"]) > 0 for item in data["ingredients"]
        )
        assert all(tag.startswith("contains-") for tag in record["review"]["tags"])

    previous = db.scalar(select(func.count()).select_from(Recipe))
    prices = db.scalar(select(func.count()).select_from(IngredientPrice))
    assert promote_everyday_sources(db, bundle)["recipes_added"] == len(records)
    assert db.scalar(select(func.count()).select_from(Recipe)) == previous
    assert promote_everyday_sources(db, bundle, dry_run=False)["recipes_added"] == len(records)
    db.flush()
    keys = {(r["data"]["source"], r["data"]["external_id"]) for r in records}
    promoted = [
        recipe
        for recipe in db.scalars(select(Recipe))
        if recipe.import_record
        and (recipe.import_record.source, recipe.import_record.external_id) in keys
    ]
    assert len(promoted) == len(records)
    assert all(recipe_quality(recipe) for recipe in promoted)
    assert all(line.quantity is not None for recipe in promoted for line in recipe.ingredients)
    assert db.scalar(select(func.count()).select_from(IngredientPrice)) == prices
    assert promote_everyday_sources(db, bundle, dry_run=False)["recipes_added"] == 0


def test_source_bundle_refuses_changed_quality_before_write(db):
    bundle = load_bundle()
    bundle["recipes"][0]["quality"]["category"] = "component"
    previous = db.scalar(select(func.count()).select_from(Recipe))
    with pytest.raises(ValueError, match="quality"):
        promote_everyday_sources(db, bundle, dry_run=False)
    assert db.scalar(select(func.count()).select_from(Recipe)) == previous


def test_legacy_refresh_preserves_valid_reviewed_supplemental_estimate(monkeypatch):
    from copy import deepcopy
    from pathlib import Path

    import app.data.promote_quantity_estimates as refresh
    from app.core.quantity_estimates import checksum, usable_quantity_estimate
    from app.data.promote_evidence_repairs import promote_evidence_repairs
    from app.data.promote_quantity_estimates import promote_quantity_estimates
    from app.repositories.recipes import list_recipe_candidates
    from research.phase1.snapshot import candidates, load

    baseline, _ = load(
        Path(__file__).resolve().parents[1] / "research/asian_catalog/catalog_expanded.json.gz"
    )
    baseline["recipes"] = [
        r for r in baseline["recipes"] if r["import"]["external_id"] == "10-2921-page-40"
    ]
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            session.add_all(candidates(baseline))
            session.flush()
            promote_evidence_repairs(session, dry_run=False)
            recipe = list_recipe_candidates(session)[0]
            item = next(
                i for i in recipe.ingredients if i.ingredient.normalized_name == "green onion"
            )
            expected = usable_quantity_estimate(item)
            assert expected and expected["quantity"] == "6.900"
            promote_quantity_estimates(session, dry_run=False)
            assert usable_quantity_estimate(item) == expected
            alternate = deepcopy(expected)
            alternate["input_hash"] = refresh.INPUT_HASH
            alternate["checksum"] = checksum(
                {k: v for k, v in alternate.items() if k != "checksum"}
            )
            build = refresh.build_quantity_estimate
            monkeypatch.setattr(
                refresh,
                "build_quantity_estimate",
                lambda line: alternate if line is item else build(line),
            )
            promote_quantity_estimates(session, dry_run=False)
            assert usable_quantity_estimate(item) == expected
    finally:
        engine.dispose()


def test_release_activation_replays_and_is_idempotent_without_touching_preview(monkeypatch):
    import json
    from datetime import UTC, datetime
    from pathlib import Path

    from sqlalchemy import event, inspect

    import app.data.promote_culinary_catalog as operator
    from app.data.promote_culinary_catalog import activate
    from app.models import (
        Customer,
        CustomerPreference,
        CustomerSession,
        DailyPriceReference,
        PriceObservation,
    )
    from app.repositories.recipes import list_recipe_candidates
    from research.culinary_cards.catalog_replay import meal_counts, seed_public
    from research.phase1.snapshot import load

    assert operator.RELEASE_READY
    baseline, _ = load(
        Path(__file__).resolve().parents[1] / "research/asian_catalog/catalog_expanded.json.gz"
    )
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            seed_public(session, baseline)
            customer = Customer(name="Fixture", email="fixture@example.invalid", password_hash="x")
            session.add(customer)
            session.flush()
            session.add_all(
                [
                    CustomerPreference(
                        customer_id=customer.id,
                        pantry=["rice"],
                        budget=300,
                        restrictions=["peanut"],
                    ),
                    CustomerSession(
                        id="fixture",
                        customer_id=customer.id,
                        access_token_hash="a" * 64,
                        refresh_token_hash="b" * 64,
                        access_expires_at=datetime(2030, 1, 1, tzinfo=UTC),
                        expires_at=datetime(2030, 1, 2, tzinfo=UTC),
                    ),
                ]
            )

        def snapshot_prices(session):
            return {
                model.__name__: [
                    tuple(getattr(row, col.key) for col in inspect(model).columns)
                    for row in session.scalars(select(model).order_by(*inspect(model).primary_key))
                ]
                for model in (
                    IngredientPrice,
                    DailyPriceReference,
                    PriceObservation,
                    Customer,
                    CustomerPreference,
                    CustomerSession,
                )
            }

        with Session(engine) as session:
            before_prices = snapshot_prices(session)

        original = operator.promote_everyday_sources
        with monkeypatch.context() as patch:

            def fail(*args, **kwargs):
                raise ValueError("injected failure")

            patch.setattr(operator, "promote_everyday_sources", fail)
            with Session(engine) as session, session.begin():
                with pytest.raises(ValueError, match="injected failure"):
                    activate(session, dry_run=False)
        assert operator.promote_everyday_sources is original

        with Session(engine) as session:
            activate(session, dry_run=False)
            session.rollback()
        with Session(engine) as session:
            assert len(list_recipe_candidates(session)) == 888

        with Session(engine) as session, session.begin():
            assert len(list_recipe_candidates(session)) == 888

            def forbid_writes(conn, cursor, statement, parameters, context, executemany):
                if statement.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
                    raise AssertionError("preview wrote to the target")

            event.listen(engine, "before_cursor_execute", forbid_writes)
            original_read_bytes = Path.read_bytes
            with monkeypatch.context() as patch:

                def checkout_bytes(path):
                    data = original_read_bytes(path)
                    if path.name in {"everyday_catalog.json", "phase1_evidence_repairs.json"}:
                        return data.replace(b"\r\n", b"\n")
                    return data

                patch.setattr(Path, "read_bytes", checkout_bytes)
                preview = activate(session)
            event.remove(engine, "before_cursor_execute", forbid_writes)
            assert preview["dry_run"] and preview["recipes"] == 927
            assert len(list_recipe_candidates(session)) == 888
            result = activate(session, dry_run=False)
            assert result["recipes"] == 927
            assert result["changes"]["safety"] == {
                "recipes_updated": 23,
                "required_water_rows": 10,
            }
            assert len(list_recipe_candidates(session)) == 927
            report = json.loads(
                (
                    Path(__file__).resolve().parents[1]
                    / "research/culinary_cards/feasibility-safety-927.json"
                ).read_text(encoding="utf-8")
            )
            assert (
                meal_counts(session, datetime.fromisoformat(baseline["captured_at"]))
                == report["scenarios"]
            )
            again = activate(session, dry_run=False)
            assert again["changes"]["estimates"]["recipes_updated"] == 0
            assert again["changes"]["evidence"]["recipes_updated"] == 0
            assert again["changes"]["everyday"]["recipes_added"] == 0
            assert again["changes"]["sources"]["recipes_added"] == 0
            assert again["changes"]["safety"] == {
                "recipes_updated": 0,
                "required_water_rows": 0,
            }
            assert snapshot_prices(session) == before_prices
        with Session(engine) as session, session.begin():
            retry = activate(session, dry_run=False)
            assert retry["changes"]["safety"] == {
                "recipes_updated": 0,
                "required_water_rows": 0,
            }
            assert retry["changes"]["everyday"]["recipes_added"] == 0
            assert retry["changes"]["sources"]["recipes_added"] == 0
            frozen, _ = load(
                Path(__file__).resolve().parents[1]
                / "research/culinary_cards/catalog-expanded.json.gz"
            )
            archives = {
                (row["import"]["source"], row["import"]["external_id"]): row["import"]["data"]
                for row in frozen["recipes"]
                if row["recipe"]["id"] >= 989
            }
            recipes = list_recipe_candidates(session)
            assert len(archives) == 39
            for recipe in recipes:
                imported = recipe.import_record
                key = imported.source, imported.external_id
                if key in archives:
                    assert {k: v for k, v in imported.data.items() if k != "phase1_safety"} == (
                        archives[key]
                    )
            water_ids = {
                recipe.id
                for recipe in recipes
                if recipe.id in range(989, 1028)
                and recipe.import_record.data.get("phase1_safety", {}).get("required_water")
            }
            assert water_ids == {991, 992, 994, 997, 998, 1002, 1004, 1010, 1011, 1020}
        with Session(engine) as session:
            recipe = next(r for r in list_recipe_candidates(session) if r.id == 991)
            next(
                i for i in recipe.ingredients if i.ingredient.normalized_name == "water"
            ).unit = "g"
            session.flush()
            with pytest.raises(ValueError, match="water evidence changed"):
                activate(session)
            session.rollback()
        with Session(engine) as session:
            recipe = next(r for r in list_recipe_candidates(session) if r.id == 991)
            recipe.import_record.fetched_at = datetime(2001, 1, 1, tzinfo=UTC)
            baseline_data, final_data = operator.release_inputs()
            with pytest.raises(ValueError, match="Source timestamp differs"):
                operator.verify_release(session, baseline_data, final_data)
    finally:
        engine.dispose()
