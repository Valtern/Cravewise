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
