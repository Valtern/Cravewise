import json

from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe
from research.everyday_sources import ordinary_release
from research.everyday_sources import second_replay_v3 as v3
from research.phase1.snapshot import candidates, load


def test_source_reviewed_replay_and_source_bindings():
    from research.everyday_sources import source_reviewed_release as release

    baseline, _ = load(v3.BASELINE)
    parent, parent_evidence, prior_held = ordinary_release.load_bundle(baseline)
    bundle, evidence, held = release.load_bundle(baseline)
    snapshot_bytes, report_bytes = release.build()
    assert snapshot_bytes == (release.HERE / release.SNAPSHOT).read_bytes()
    assert report_bytes == (release.HERE / release.REPORT).read_bytes()
    frozen, payload_hash = load(release.HERE / release.SNAPSHOT)
    report = json.loads(report_bytes)
    assert report["payload_sha256"] == payload_hash
    assert report["prices_added"] == 0
    for field in ("recipes", "ingredients"):
        assert frozen[field][: len(baseline[field])] == baseline[field]
    retained = {release.KEY(row["data"]) for row in bundle["recipes"]}
    assert isinstance(held, frozenset)
    assert prior_held <= held and not held & retained
    assert retained <= {release.KEY(row["data"]) for row in parent["recipes"]}
    assert retained | held == {release.KEY(row) for row in evidence["sources"]}
    assert [
        {k: v for k, v in row.items() if k != "content_hash"} for row in evidence["sources"]
    ] == [
        {k: v for k, v in row.items() if k != "content_hash"} for row in parent_evidence["sources"]
    ]
    assert {
        ("wikibooks", "476297"),
        ("wikibooks", "180182"),
        ("wikibooks", "85651"),
        ("wikibooks", "210770"),
    } <= held
    assert report["additions"] == len(retained)
    assert report["retained_source_ingredient_lines"] == sum(
        len(row["data"]["ingredients"]) for row in bundle["recipes"]
    )
    assert report["retained_methods"] == len(retained)
    assert report["quantity_corrections"]
    inputs = report["operator_input"]
    assert inputs["bundle_sha256"] == v3.hash_value(bundle)
    assert inputs["evidence_sha256"] == v3.hash_value(evidence)
    assert inputs["held_source_keys_sha256"] == v3.hash_value(sorted(held))


def test_corrected_source_quantities_and_optionality_in_serving():
    from research.everyday_sources import source_reviewed_release as release

    snapshot, _ = load(release.HERE / release.SNAPSHOT)
    recipes = {
        (r.import_record.source, r.import_record.external_id): r for r in candidates(snapshot)
    }
    assert release.CARP not in recipes
    for key, name, value in ((release.TOFU, "cornstarch", 50), (release.CHIVES, "cooking oil", 10)):
        result = evaluate_recipe(recipes[key], MealSearchConstraints(budget=None))
        line = next(item for item in result.missing_ingredients if item.name == name)
        assert line.quantity == value and line.source_measure
    for key, names in release.OPTIONAL.items():
        recipe = recipes[key]
        required = {
            line.ingredient.normalized_name for line in recipe.ingredients if not line.is_optional
        }
        assert names.isdisjoint(required)
        assert evaluate_recipe(
            recipe,
            MealSearchConstraints(
                budget=None, cook_now=True, available_ingredients=sorted(required)
            ),
        )
        for name in names:
            assert (
                evaluate_recipe(
                    recipe, MealSearchConstraints(budget=None, excluded_ingredients=[name])
                )
                is None
            )
    for key, (servings, _) in release.SERVINGS.items():
        assert recipes[key].servings == servings
    assert "on corn tortillas" in recipes[release.BURRITO].name
