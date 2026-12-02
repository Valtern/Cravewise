import json

from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe
from research.everyday_sources import ordinary_release
from research.everyday_sources import second_replay_v3 as v3
from research.phase1.snapshot import candidates, load


def test_ordinary_release_reproduces_frozen_artifacts():
    snapshot, report = ordinary_release.build()
    assert snapshot == (ordinary_release.HERE / ordinary_release.SNAPSHOT).read_bytes()
    assert report.decode() == (ordinary_release.HERE / ordinary_release.REPORT).read_text("utf-8")


def test_ordinary_release_excludes_held_sources_from_production_evaluation():
    baseline, _ = load(v3.BASELINE)
    bundle, sources, held = ordinary_release.load_bundle(baseline)
    frozen, _ = load(ordinary_release.HERE / ordinary_release.SNAPSHOT)
    report = json.loads((ordinary_release.HERE / ordinary_release.REPORT).read_text("utf-8"))
    source_keys = {ordinary_release.KEY(row) for row in sources["sources"]}
    retained = {ordinary_release.KEY(row["data"]) for row in bundle["recipes"]}
    assert len(source_keys) == 166
    assert len(held) == 26 and len(retained) == 140
    assert not held & retained and source_keys == held | retained

    assert {("wikibooks", "20265"), ("wikibooks", "17921")} <= held
    released = candidates(frozen)
    assert not held & {(r.import_record.source, r.import_record.external_id) for r in released}
    reported = {
        ordinary_release.KEY(row)
        for row in report["publisher_inventory"]
        if row["status"] == "retained"
    }
    assert reported == retained
    for ingredient in ("bean sprouts", "mung bean sprout"):
        constraints = MealSearchConstraints(
            budget=None, excluded_ingredients=[ingredient], recipe_scope="all"
        )
        eligible = {
            (r.import_record.source, r.import_record.external_id)
            for r in released
            if evaluate_recipe(r, constraints) is not None
        }
        assert not held & eligible
        assert ("wikibooks", "18236") in eligible  # Tarator remains when sprouts are excluded.
