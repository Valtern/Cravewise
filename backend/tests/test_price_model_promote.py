from copy import deepcopy
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.data.price_model import checksum, load_inputs, modeled_references
from app.data.price_model_promote import save_models
from app.models import DailyPriceReference, Ingredient, IngredientPrice

NOW = datetime(2026, 10, 7, 12, tzinfo=UTC)


def test_promotion_replay_and_source_version_changes_are_immutable():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    refs = modeled_references(load_inputs(), {("salt", "g")})
    with Session(engine) as session, session.begin():
        session.add(Ingredient(name="salt", normalized_name="salt"))
    with Session(engine) as session, session.begin():
        assert save_models(session, refs, NOW)["added"] == 1
        assert save_models(session, refs, NOW)["added"] == 0
        changed = deepcopy(refs)
        changed[0]["data"]["input_hash"] = "1" * 64
        changed[0]["fingerprint"] = checksum(changed[0]["data"])
        assert save_models(session, changed, NOW)["activated"] == 1
        assert save_models(session, refs, NOW)["activated"] == 0
        rows = list(session.scalars(select(DailyPriceReference)))
        assert len(rows) == 2
        assert sum(r.is_current for r in rows) == 1
        assert rows[0].data == refs[0]["data"]
        assert len(list(session.scalars(select(IngredientPrice)))) == 2
    engine.dispose()


def test_bad_batch_fails_before_any_reference_is_staged():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    refs = modeled_references(load_inputs(), {("salt", "g"), ("plain flour", "g")})
    refs[-1]["fingerprint"] = "bad"
    with Session(engine) as session, session.begin():
        session.add_all([Ingredient(name=n, normalized_name=n) for n in ["salt", "plain flour"]])
    with Session(engine) as session, session.begin():
        with pytest.raises(ValueError):
            save_models(session, refs, NOW)
        assert list(session.scalars(select(DailyPriceReference))) == []
        assert list(session.scalars(select(IngredientPrice))) == []
    engine.dispose()


def test_supplementary_scope_does_not_archive_unrelated_current_models():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        session.add_all([Ingredient(name=n, normalized_name=n) for n in ["salt", "plain flour"]])
        salt = modeled_references(load_inputs(), {("salt", "g")})
        flour = modeled_references(load_inputs(), {("plain flour", "g")})
        save_models(session, salt, NOW)
        save_models(session, flour, NOW, replace_all=False)
        assert {
            r.data["canonical"]
            for r in session.scalars(select(DailyPriceReference))
            if r.is_current
        } == {"salt", "plain flour"}
        assert save_models(session, flour, NOW, replace_all=False)["added"] == 0
    engine.dispose()
