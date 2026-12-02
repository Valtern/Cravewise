"""Evaluation must preserve unknowns, independence and real displayed results."""

from copy import deepcopy

import pytest

from research.ground_truth.assessment import finalize, signature, validate_review
from research.ground_truth.metrics import evaluate


def fixture():
    case = {"id": "q", "conditions": [{"id": "c", "claim": "cold soup", "importance": "essential"}]}
    bundle = {
        "id": "frozen",
        "cases": [case],
        "documents": {"1": {"evidence": "Serve cold."}},
        "queries": {"q": {"eligible": [1, 2], "pool": [1]}},
    }
    intent = {
        "target": "cold soup",
        "conditions": case["conditions"],
        "state": "answerable",
        "reason": "Explicit request",
        "clarification": "",
        "locked": True,
    }
    card = {
        "outcome": "complete",
        "reason": "Soup served cold",
        "conditions": {
            "c": {
                "state": "supported",
                "basis": "explicit",
                "quote": "Serve cold.",
                "reason": "Final step",
            }
        },
    }
    review = {
        "bundle_id": "frozen",
        "kind": "human_assessment",
        "role": "A",
        "human_attested": True,
        "queries": {"q": {"intent": intent, "cards": {"1": card}}},
    }
    return bundle, review


def gold(review):
    result = deepcopy(review)
    result.update(
        kind="human_adjudication",
        independent_humans_confirmed=True,
        status="human_adjudicated_pilot",
    )
    return result


def test_ai_exploration_cannot_enter_human_scoring_path():
    bundle, review = fixture()
    review["kind"] = "ai_exploratory"
    with pytest.raises(ValueError, match="human"):
        validate_review(bundle, review)


def test_exact_quotes_and_eligible_ids_are_validated():
    bundle, review = fixture()
    validate_review(bundle, review)
    review["queries"]["q"]["cards"]["1"]["conditions"]["c"]["quote"] = "served frozen"
    with pytest.raises(ValueError, match="quote"):
        validate_review(bundle, review)


def test_no_match_in_a_shallow_pool_cannot_become_unsupported():
    bundle, review = fixture()
    review["queries"]["q"]["intent"]["state"] = "unsupported"
    with pytest.raises(ValueError, match="exhaustive"):
        validate_review(bundle, review)


def test_unknown_source_support_cannot_silently_become_complete():
    bundle, review = fixture()
    review["queries"]["q"]["cards"]["1"]["conditions"]["c"].update(
        state="unknown", basis="not_established"
    )
    run = {"q": {"shown": [1], "action": "recommend", "claims_complete": []}}
    result = evaluate(bundle, gold(review), run)
    assert result["complete_success5"]["numerator"] == 0
    assert result["complete_success5"]["denominator"] == 0
    assert result["useful_success5_bounds"] == [1, 1]


def test_inference_and_explicit_source_policies_are_reported_separately():
    bundle, review = fixture()
    review["queries"]["q"]["cards"]["1"]["conditions"]["c"]["basis"] = "inference"
    result = evaluate(
        bundle, gold(review), {"q": {"shown": [1], "action": "recommend", "claims_complete": []}}
    )
    assert result["complete_success5"] == {"numerator": 1, "denominator": 1}
    assert result["strict_source_complete_shown"] == 0


def test_short_lists_keep_five_slot_denominator_and_unjudged_bounds():
    bundle, review = fixture()
    result = evaluate(
        bundle, gold(review), {"q": {"shown": [1, 2], "action": "recommend", "claims_complete": []}}
    )
    assert result["complete_p5_bounds"] == [0.2, 0.4]
    assert result["judged_exposure_fraction"] == [1, 2]
    assert result["complete_success5"] == {"numerator": 1, "denominator": 1}


def test_always_abstain_fails_known_answerable_and_cannot_inflate_overall():
    bundle, review = fixture()
    result = evaluate(
        bundle, gold(review), {"q": {"shown": [], "action": "no_match", "claims_complete": []}}
    )
    assert result["false_abstentions"] == 1
    assert result["complete_success5"]["numerator"] == 0
    assert result["overall_helpful"] == {"numerator": 0, "denominator": 1}


def test_ordinary_alternative_is_not_an_explicit_false_complete_claim():
    bundle, review = fixture()
    card = review["queries"]["q"]["cards"]["1"]
    card["outcome"] = "unsuitable"
    card["conditions"]["c"].update(state="contradicted", reason="Different final state")
    review["queries"]["q"]["intent"]["state"] = "unresolved"
    result = evaluate(
        bundle, gold(review), {"q": {"shown": [1], "action": "recommend", "claims_complete": []}}
    )
    assert result["false_complete_claims"] == 0
    assert result["overall_helpful"] is None


def test_schema_rejects_unlocked_intent_and_duplicate_system_results():
    bundle, review = fixture()
    review["queries"]["q"]["intent"]["locked"] = False
    with pytest.raises(ValueError, match="locked"):
        validate_review(bundle, review)
    review["queries"]["q"]["intent"]["locked"] = True
    with pytest.raises(ValueError, match="duplicate"):
        evaluate(
            bundle,
            gold(review),
            {"q": {"shown": [1, 1], "action": "recommend", "claims_complete": []}},
        )


def test_adjudication_preserves_provenance_and_cannot_drop_disagreements():
    bundle, a = fixture()
    b = deepcopy(a)
    b["role"] = "B"
    b["queries"]["q"]["cards"]["1"]["outcome"] = "useful_partial"
    final = gold(a)
    final["source_reviews"] = [signature(a), signature(b)]
    final["queries"]["q"]["adjudication_reason"] = "Rechecked source, retain complete."
    result = finalize(bundle, a, b, final)
    assert result["disagreements"][0]["unit"] == "card"
    del final["queries"]["q"]["cards"]["1"]
    with pytest.raises(ValueError, match="cannot drop"):
        finalize(bundle, a, b, final)


def test_underspecified_intent_cannot_count_as_complete_from_a_guessed_branch():
    bundle, review = fixture()
    review["queries"]["q"]["intent"]["state"] = "underspecified"
    result = evaluate(
        bundle, gold(review), {"q": {"shown": [1], "action": "recommend", "claims_complete": []}}
    )
    assert result["displayed_complete_fraction"] == [0, 1]
    assert result["overall_helpful"] == {"numerator": 0, "denominator": 1}


def test_blinded_pages_exclude_model_ranks_strata_and_authorship():
    from research.craving_diagnosis.diagnose import read
    from research.ground_truth.build import ROOT
    from research.ground_truth.package import payload

    bundle = read(ROOT / "bundle.json.gz")
    a, b = payload(bundle, "A"), payload(bundle, "B")
    assert [c["id"] for c in a["cases"]] != [c["id"] for c in b["cases"]]
    for case in a["cases"]:
        assert set(case) == {"id", "text", "conditions", "scope", "pool", "eligible"}
    assert not {"queries", "rankings", "channels", "draft_stratum"} & a.keys()
    assert all(set(q["baseline"]["shown"]) <= set(q["pool"]) for q in bundle["queries"].values())
    assert all(set(q["pool"]) <= set(q["eligible"]) for q in bundle["queries"].values())


def test_draft_groups_and_exhaustive_subsets_preserve_freeze():
    from research.craving_diagnosis.diagnose import read
    from research.ground_truth.build import ROOT

    bundle = read(ROOT / "bundle.json.gz")
    cases = bundle["cases"]
    assert len(cases) == 36
    dev = {c["group"] for c in cases if c["split"] == "development"}
    val = {c["group"] for c in cases if c["split"] == "validation"}
    assert not dev & val
    for case in cases:
        q = bundle["queries"][case["id"]]
        if case["exhaustive_review"]:
            assert set(q["pool"]) == set(q["eligible"])


def test_unjudged_answerable_display_leaves_overall_outcome_unresolved():
    bundle, review = fixture()
    result = evaluate(
        bundle, gold(review), {"q": {"shown": [2], "action": "recommend", "claims_complete": []}}
    )
    assert result["overall_helpful"] is None
    assert result["overall_helpful_bounds"] == [0, 1]


def test_unattested_response_utility_cannot_inflate_composite():
    bundle, review = fixture()
    run = {"q": {"shown": [], "action": "clarify", "claims_complete": []}}
    with pytest.raises(ValueError, match="Response utility"):
        evaluate(bundle, gold(review), run, {"q": {"helpful": True, "reason": "AI guess"}})
