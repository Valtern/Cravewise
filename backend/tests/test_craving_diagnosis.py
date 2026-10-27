"""Research accounting must not turn unjudged items into catalog negatives."""

import numpy as np
import pytest

from research.craving_diagnosis.diagnose import analyze, classes, opportunity, read
from research.craving_diagnosis.probe import ROOT, evaluate


def test_unjudged_catalog_retains_oracle_uncertainty():
    row = opportunity(list(range(1, 11)), {i: 3 for i in range(1, 6)}, 1)
    assert row["p5"] == 0
    assert row["observed_pool_oracle_p5"] == 0
    assert row["catalog_oracle_p5_bounds"] == [0, 1]
    assert row["observed_capacity_capture"] is None


def test_one_answer_does_not_require_five_answers():
    row = opportunity(list(range(1, 7)), {1: 0, 2: 3, 3: 3, 4: 3, 5: 3}, 0)
    assert row["success5"] == 1
    assert row["p5"] == row["observed_pool_oracle_p5"] == 0.2
    assert row["observed_capacity_capture"] == 1
    assert row["catalog_oracle_p5_bounds"] == [0.2, 0.4]


def test_unknown_top_five_and_ineligible_labels_are_rejected():
    with pytest.raises(ValueError, match="judged"):
        opportunity([1, 2, 3, 4, 5], {1: 0}, 0)
    with pytest.raises(ValueError, match="membership"):
        opportunity([1, 2, 3, 4, 5], {6: 0}, 0)
    with pytest.raises(ValueError, match="distribution"):
        classes({"1": [1, 1, 0, 0]})


def test_frozen_exploratory_accounting_reproduces():
    report = analyze()
    assert report == read(ROOT / "opportunity.json.gz")
    assert report["judged_pairs"] == 1726
    assert report["summary"]["baseline"]["complete"]["success_queries"] == 24
    assert report["summary"]["teacher"]["complete"]["success_queries"] == 23
    assert report["funnel"]["known_useful_in_dense50"]["queries_with_observed_useful"] == 38


def test_probe_results_retain_all_frozen_cases_and_expose_serving_guards():
    cases, result = read(ROOT / "probes.json"), read(ROOT / "probe-results.json")
    assert {c["id"] for c in cases} == {c["id"] for c in result["rows"]}
    guarded = [r for r in result["rows"] if "restriction_guidance" in r["query_status"]]
    assert len(guarded) == 2
    assert all(len(c["queries"]) == len(c["documents"]) == 2 for c in cases)


def test_a_constant_encoder_cannot_pass_bidirectional_discrimination():
    class Constant:
        def encode(self, texts):
            return np.ones((len(texts), 2))

    rows = evaluate(Constant(), read(ROOT / "probes.json"))
    assert all(not row["both_directions_correct"] for row in rows)


def test_support_audit_is_complete_and_quotes_remain_source_exact():
    cases = {r["id"]: r for r in read(ROOT / "source-cases.json")}
    rows = read(ROOT / "agy/source-audit-response.txt")["rows"]
    assert len(rows) == len(cases) == 18
    assert {r["id"] for r in rows} == set(cases)
    for row in rows:
        assert row["quote"] is None or row["quote"] in cases[row["id"]]["document"]
