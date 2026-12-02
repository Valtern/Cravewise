from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

from app.core.database import Base
from app.data.ingestion.mappings import CANONICAL
from app.data.prepare_source_aware import _bounded_windows
from app.data.promote_culinary_catalog import activate as activate_927
from app.models import Customer, CustomerPreference, CustomerSession, Ingredient, Recipe
from app.repositories.recipes import list_recipe_candidates
from app.services import semantic, source_evidence
from ops import promote_culinary_expansion as expansion
from ops import verify_culinary_expansion_indexes as indexes
from research.culinary_cards.catalog_replay import meal_counts, seed_public
from research.everyday_sources import ordinary_release, reviewed_release
from research.everyday_sources import second_replay_v3 as v3
from research.everyday_sources.second_replay_v2 import verify_serving
from research.phase1.snapshot import candidates

EVIDENCE = Path(__file__).resolve().parents[1] / "research/everyday_sources"


@pytest.fixture(scope="module")
def release():
    return expansion.load_release(EVIDENCE)


def test_release_is_pinned_to_reviewed_replay_and_excludes_all_holds(release):
    assert len(release.baseline["recipes"]) == 927
    assert len(release.final["recipes"]) == 1067
    assert len(release.bundle["recipes"]) == 140
    assert len(release.held) == 26
    assert not release.held & release.quality.keys()
    assert release.bundle["correction_version"] == ordinary_release.VERSION
    assert release.final["recipes"][:927] == release.baseline["recipes"]
    assert (
        release.final["ingredients"][: len(release.baseline["ingredients"])]
        == (release.baseline["ingredients"])
    )
    assert all(
        not row["prices"]
        for row in release.final["ingredients"][len(release.baseline["ingredients"]) :]
    )


def test_tampered_ledger_refuses_to_load(tmp_path):
    (tmp_path / "second-v2-exact-change-ledger.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="Frozen expansion input changed"):
        expansion.load_release(tmp_path)


@pytest.mark.parametrize("name", [ordinary_release.SNAPSHOT, ordinary_release.REPORT])
def test_legacy_release_files_cannot_replace_reviewed_freeze(tmp_path, name):
    ledger = v3.V2_LEDGER
    (tmp_path / ledger.name).write_bytes(ledger.read_bytes())
    for artifact in (ordinary_release.SNAPSHOT, ordinary_release.REPORT):
        source = (
            {
                ordinary_release.SNAPSHOT: reviewed_release.SNAPSHOT,
                ordinary_release.REPORT: reviewed_release.REPORT,
            }[artifact]
            if artifact == name
            else artifact
        )
        (tmp_path / artifact).write_bytes((EVIDENCE / source).read_bytes())
    with pytest.raises(ValueError, match=f"Frozen expansion input changed: {name}"):
        expansion.load_release(tmp_path)


def test_original_166_cannot_be_loaded_as_the_corrected_release(tmp_path, monkeypatch):
    original, _ = expansion.second_replay_v2.original_inputs()
    substitute = tmp_path / "second-candidates-v2.json.gz"
    substitute.write_bytes(original.read_bytes())
    monkeypatch.setattr(expansion.second_replay_v2, "CANDIDATES", substitute)
    with pytest.raises(ValueError, match="Frozen expansion input changed"):
        expansion.load_release(EVIDENCE)


def test_write_is_held_before_the_database_is_opened(monkeypatch):
    monkeypatch.setattr(expansion, "RELEASE_READY", False)
    engine = create_engine("sqlite://")
    try:
        with pytest.raises(ValueError, match="pending independent review"):
            expansion.activate(engine, None, dry_run=False)
    finally:
        engine.dispose()


def test_postgres_requires_the_fixed_development_target_and_tls():
    direct, pooled = sorted(expansion.DEVELOPMENT_HOSTS)
    for host in (direct, pooled):
        expansion.check_target(f"postgresql://{host}/dev?sslmode=require", host)
    with pytest.raises(ValueError):
        expansion.check_target(
            "postgresql://unapproved.test/dev?sslmode=require", "unapproved.test"
        )
    with pytest.raises(ValueError):
        expansion.check_target(f"postgresql://{direct}/dev?sslmode=require", pooled)
    with pytest.raises(ValueError):
        expansion.check_target(f"postgresql://{direct}/dev", direct)
    with pytest.raises(ValueError):
        expansion.check_target(f"postgresql://{direct}/dev?sslmode=require&host=other.test", direct)


def test_source_window_splits_preserve_full_text_without_truncation():
    tokenizer = Tokenizer(WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = Whitespace()
    text = " ".join(["word"] * 350)
    short = (0, 19)
    assert _bounded_windows(text, [short], "Title", tokenizer) == [short]
    windows = _bounded_windows(text, [(0, len(text))], "Title", tokenizer)
    assert len(windows) > 1
    assert windows[0][0] == 0 and windows[-1][1] == len(text)
    assert all(left[1] > right[0] for left, right in pairwise(windows))
    assert all(len(tokenizer.encode(f"Title. {text[a:b]}").ids) <= 256 for a, b in windows)


@pytest.mark.parametrize(
    ("verify", "base", "message"),
    [
        (indexes._verify_ordinary, semantic.INDEX_PATH, "Ordinary coverage, lineage"),
        (indexes._verify_source, indexes.SOURCE_PATH, "Source-Aware representation, lineage"),
    ],
)
def test_serving_index_cannot_pass_as_reviewed(verify, base, message, release):
    baseline, full = candidates(release.baseline), candidates(release.final)
    with pytest.raises(ValueError, match=f"{message}|Frozen serving index differs"):
        verify(base, base, baseline, full, release.snapshot_sha256)


@pytest.fixture
def target(tmp_path, release):
    engine = create_engine(f"sqlite:///{tmp_path / 'catalog.db'}", connect_args={"timeout": 0.05})
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session, session.begin():
            seed_public(session, release.originals)
            assert activate_927(session, dry_run=True)["recipes"] == 927
            assert activate_927(session, dry_run=False)["recipes"] == 927

        with Session(engine) as session, session.begin():
            assert activate_927(session, dry_run=True)["changes"]["sources"]["recipes_added"] == 0
            assert activate_927(session, dry_run=False)["recipes"] == 927
            # Occupy high IDs to force production-style sequence differences.
            session.add(Recipe(id=8000, name="Archived fixture", instructions="", is_active=False))
            session.add(Ingredient(id=9000, name="Test fixture", normalized_name="test fixture"))
            customer = Customer(name="Synthetic", email="fixture@example.test", password_hash="-")
            session.add(customer)
            session.flush()
            session.add_all(
                [
                    CustomerPreference(customer_id=customer.id, pantry=["water"], restrictions=[]),
                    CustomerSession(
                        id="synthetic",
                        customer_id=customer.id,
                        access_token_hash="a" * 64,
                        refresh_token_hash="b" * 64,
                        access_expires_at=datetime(2027, 1, 1, tzinfo=UTC),
                        expires_at=datetime(2027, 1, 2, tzinfo=UTC),
                    ),
                ]
            )
        yield engine
    finally:
        engine.dispose()


def _all_rows(engine):
    with engine.connect() as connection:
        return {
            table: {
                tuple(row[col] for col in table.primary_key): dict(row)
                for row in connection.execute(select(table)).mappings()
            }
            for table in Base.metadata.sorted_tables
        }


def _documents(recipes):
    return {
        (r.import_record.source, r.import_record.external_id): (
            semantic.fingerprint(semantic.recipe_text(r)),
            source_evidence.fingerprint(source_evidence.source_text(r)),
        )
        for r in recipes
    }


def test_full_normal_replay_uses_read_only_preview_preserves_rows_and_retries(
    target, release, monkeypatch
):
    before = _all_rows(target)
    declared_before = CANONICAL.copy()
    preview_sql = []

    def record_sql(connection, cursor, sql, parameters, context, executemany):
        preview_sql.append(sql)

    event.listen(target, "before_cursor_execute", record_sql)
    try:
        preview = expansion.activate(target, EVIDENCE)
    finally:
        event.remove(target, "before_cursor_execute", record_sql)
    assert (preview["recipes"], preview["recipes_added"], preview["ingredients_added"]) == (
        1067,
        140,
        126,
    )
    assert preview["dry_run"] and preview["release_ready"] == expansion.RELEASE_READY
    assert all(sql.split()[0].upper() in {"PRAGMA", "SELECT", "BEGIN"} for sql in preview_sql)
    assert "PRAGMA query_only = ON" in preview_sql
    assert _all_rows(target) == before

    monkeypatch.setattr(expansion, "RELEASE_READY", True)
    applied = expansion.activate(target, EVIDENCE, dry_run=False)
    assert (applied["recipes"], applied["recipes_added"], applied["prices_added"]) == (1067, 140, 0)
    committed = _all_rows(target)
    assert all(
        committed[table] == rows for table, rows in before.items() if table not in expansion.CATALOG
    )
    assert all(
        {key: committed[table][key] for key in rows} == rows for table, rows in before.items()
    )
    assert CANONICAL == declared_before
    with Session(target) as session:
        recipes = list_recipe_candidates(session, serving=True)
        assert len(recipes) == 1067
        assert sum(recipe.id > 8000 for recipe in recipes) == 140
        assert _documents(recipes) == _documents(candidates(release.final))
    with Session(target) as session:
        _, _, ledger = v3.load_correction(release.baseline)
        ledger["changes"] = [
            row
            for row in ledger["changes"]
            if expansion.second_replay_v2.record_key(row) not in release.held
        ]
        ledger["held"] = [
            {"source": source, "external_id": external} for source, external in release.held
        ]
        assert verify_serving(session, release.bundle, ledger)["held_recipes_absent"] == 26
        counts = meal_counts(session, datetime.fromisoformat(release.final["captured_at"]))
        assert (counts["vegetarian"]["count"], counts["vegan"]["count"]) == (24, 9)

    for dry_run in (True, False):
        retry = expansion.activate(target, EVIDENCE, dry_run=dry_run)
        assert retry["recipes"] == 1067 and retry["recipes_added"] == 0
        assert _all_rows(target) == committed


def test_writer_lock_and_full_rollback_on_post_promotion_failure(target, monkeypatch):
    monkeypatch.setattr(expansion, "RELEASE_READY", True)
    before = _all_rows(target)
    with target.connect() as blocker:
        blocker.exec_driver_sql("BEGIN IMMEDIATE")
        with pytest.raises(OperationalError, match="database is locked"):
            expansion.activate(target, EVIDENCE, dry_run=False)
        blocker.rollback()
    assert _all_rows(target) == before

    verify = expansion._verify

    def fail_after_insert(session, selected, snapshot, catalog):
        verify(session, selected, snapshot, catalog)
        if snapshot is selected.final:
            assert len(catalog[Recipe.__table__]) - len(before[Recipe.__table__]) == 140
            raise ValueError("Injected verification failure after flush")

    monkeypatch.setattr(expansion, "_verify", fail_after_insert)
    with pytest.raises(ValueError, match="Injected verification failure after flush"):
        expansion.activate(target, EVIDENCE, dry_run=False)
    assert _all_rows(target) == before
