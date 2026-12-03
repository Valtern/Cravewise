"""Committed experiment observations remain reproducible without model downloads."""

from research.source_aware.evaluate import bounds
from research.source_aware.verify import verify


def test_unjudged_cards_have_bounds_instead_of_assumed_irrelevance():
    result = bounds([1, 2, 3, 4, 5], {"1": [0, 1, 0, 0], "2": [0, 0, 0, 1]})
    assert result["useful_p5_lower"] == 0.2
    assert result["useful_p5_upper"] == 0.8
    assert result["complete_p5_lower"] == 0
    assert result["complete_p5_upper"] == 0.6
    assert result["unjudged_top5"] == 3


def test_source_aware_observations_and_metrics_reproduce():
    verify()


def test_index_matches_every_source_despite_relationship_order():
    import gzip
    import json
    from pathlib import Path

    from app.services.source_aware import INDEX_PATH
    from app.services.source_evidence import fingerprint, source_text
    from research.phase1.snapshot import candidates, load

    records = json.loads(gzip.decompress(INDEX_PATH.read_bytes()))["records"]
    snapshot = (
        Path(__file__).parents[1] / "research/everyday_sources/source-reviewed-catalog.json.gz"
    )
    recipes = candidates(load(snapshot)[0])
    assert len(recipes) == len(records) == 942
    for recipe in recipes:
        text = source_text(recipe)
        assert fingerprint(text) in records
        recipe.ingredients = list(reversed(recipe.ingredients))
        assert source_text(recipe) == text
