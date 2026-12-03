"""Synthetic records only: private participant exports never enter the test suite."""

import json
from datetime import UTC, datetime

import pytest

from research.human_feedback.analysis import analyze, load_export, publication_summary
from research.human_feedback.retrospective import retained_records


def fixture():
    person = {
        "id": "participant",
        "created": "2026-10-20T00:00:00Z",
        "consent_version": "cravewise-human-study-2026-10-20-v1",
        "training_consent": 0,
    }
    search = {
        "id": "search",
        "participant_id": "participant",
        "state": "ready",
        "status": "semantic",
        "craving": "synthetic noodles",
        "preferences": "{}",
        "completed": "yes",
        "overall_notes": "private comment",
        "metadata": json.dumps({"gpu_applied": True}),
    }
    arms = [
        {
            "id": system,
            "search_id": "search",
            "system": system,
            "position": index,
            "ranking": "[1,2,3,4,5,6]",
            "delivered": "[1,2,3,4,5,6]",
            "details": "[]",
            "metadata": json.dumps({"applied": True, "live_inference": True}),
            "submitted": "yes",
            "selected_id": None,
            "selected_rank": None,
            "outcome": "none",
            "notes": "",
        }
        for index, system in enumerate(("minilm", "gpu"))
    ]
    arms[0].update(selected_id=6, selected_rank=6, outcome="partial")
    grades = [
        {"arm_id": "minilm", "recipe_id": 6, "rank": 6, "grade": "partial", "notes": ""},
        {
            "arm_id": "gpu",
            "recipe_id": 1,
            "rank": 1,
            "grade": "unjudged",
            "notes": "note without grade",
        },
    ]
    manifest = {"participants": [person], "searchIds": ["search"], "withdrawals": []}
    record = {
        "searches": [search],
        "arms": arms,
        "judgments": grades,
        "withdrawals": [],
        "recipeChunks": [],
    }
    validity = {"labels": [{"row": "S001", "category": "food"}]}
    return manifest, [record], validity


def run(manifest, records, validity):
    return analyze(manifest, records, validity, at=datetime(2026, 10, 21, tzinfo=UTC))


def test_retrospective_honors_new_withdrawals_and_removed_searches(monkeypatch):
    manifest, records, _ = fixture()
    manifest["participants"][0]["created"] = datetime.now(UTC).isoformat()
    current = {**manifest, "format": "cravewise-study-manifest-v1"}
    monkeypatch.setattr(
        "research.human_feedback.retrospective.load_export", lambda _: (manifest, records)
    )
    assert retained_records(None, current) == records
    assert retained_records(None, {**current, "searchIds": []}) == []
    assert (
        retained_records(None, {**current, "withdrawals": [{"participant_id": "participant"}]})
        == []
    )


def test_missing_grades_are_not_negatives_and_selection_beyond_five_is_preserved():
    result = run(*fixture())
    m = result["food_pairs"]["systems"]["minilm"]
    assert m["selected_top5"] == 0 and m["selected_any"] == 1
    assert m["selected_ranks"] == [6]
    assert result["inventory"]["explicit_grades"] == 1
    assert result["inventory"]["unjudged_rows"] == 1
    assert result["food_pairs"]["systems"]["gpu"]["top5_unjudged_slots"] == 5
    assert result["food_pairs"]["paired_top5"]["both_fail"] == 1
    assert result["inventory"]["notes"]["recipe"] == 1
    assert "private comment" not in json.dumps(result)
    assert "synthetic noodles" not in json.dumps(result)
    assert "participant" not in result.get("participant_ids", [])


@pytest.mark.parametrize("rank", [0, -1, True, 7])
def test_invalid_detail_rank_cannot_use_python_negative_indexing(rank):
    manifest, records, validity = fixture()
    records[0]["arms"][0]["details"] = json.dumps([{"recipeId": 6, "rank": rank}])
    result = run(manifest, records, validity)
    assert result["inventory"]["invalid_pairs"] == 1
    assert result["food_pairs"]["pairs"] == 0


def test_incomplete_guarded_and_failed_attempts_do_not_become_model_failures():
    manifest, records, validity = fixture()
    records[0]["arms"][1]["submitted"] = None
    result = run(manifest, records, validity)
    assert result["inventory"]["incomplete_pairs"] == 1
    assert result["food_pairs"]["pairs"] == 0
    records[0]["searches"][0]["status"] = "restriction_guidance"
    assert run(manifest, records, validity)["inventory"]["guarded"] == 1
    records[0]["searches"][0]["state"] = "failed"
    assert run(manifest, records, validity)["inventory"]["failed"] == 1


def test_mismatched_feasibility_and_inconsistent_selection_are_quarantined():
    manifest, records, validity = fixture()
    records[0]["arms"][1]["ranking"] = "[2,3,4,5,6]"
    assert run(manifest, records, validity)["inventory"]["invalid_pairs"] == 1
    manifest, records, validity = fixture()
    records[0]["judgments"][0]["grade"] = "not_match"
    assert run(manifest, records, validity)["inventory"]["invalid_pairs"] == 1


def test_withdrawn_and_expired_records_are_excluded_even_with_training_consent():
    manifest, records, validity = fixture()
    records[0]["withdrawals"] = [{"participant_id": "participant"}]
    assert run(manifest, records, validity)["inventory"]["retained_attempts"] == 0
    manifest, records, validity = fixture()
    manifest["participants"][0].update(created="2026-01-01T00:00:00Z", training_consent=1)
    assert run(manifest, records, validity)["inventory"]["retained_attempts"] == 0


def test_query_validity_excludes_no_food_failure_and_requires_every_frozen_label():
    manifest, records, validity = fixture()
    validity["labels"][0]["category"] = "non_food"
    result = run(manifest, records, validity)
    assert result["all_pairs"]["pairs"] == 1 and result["food_pairs"]["pairs"] == 0
    validity["labels"][0]["category"] = "mixed"
    assert run(manifest, records, validity)["food_and_mixed_pairs"]["pairs"] == 1
    validity["labels"] = []
    with pytest.raises(ValueError, match="validity"):
        run(manifest, records, validity)


def test_repeated_queries_stay_in_primary_and_first_query_sensitivity_is_separate():
    manifest, records, validity = fixture()
    duplicate = json.loads(json.dumps(records[0]))
    duplicate["searches"][0]["id"] = "second"
    for arm in duplicate["arms"]:
        arm["id"] += "-second"
    for row in duplicate["judgments"]:
        row["arm_id"] += "-second"
    manifest["searchIds"].append("second")
    records.append(duplicate)
    validity["labels"].append({"row": "S002", "category": "food"})
    result = run(manifest, records, validity)
    assert result["food_pairs"]["pairs"] == 2
    assert result["first_exact_query_and_constraints_pairs"]["pairs"] == 1


def test_manifest_mismatch_and_duplicate_labels_cannot_silently_change_denominator():
    manifest, records, validity = fixture()
    with pytest.raises(ValueError, match="manifest"):
        run(manifest, [], validity)
    validity["labels"].append(validity["labels"][0])
    with pytest.raises(ValueError, match="validity"):
        run(manifest, records, validity)


def test_documented_downloaded_jsonl_is_read_without_rewriting_original(tmp_path):
    manifest, records, _ = fixture()
    manifest["format"] = "cravewise-study-manifest-v1"
    raw = "\n".join(json.dumps(row) for row in [manifest, *records]) + "\n"
    path = tmp_path / "synthetic.jsonl"
    path.write_text(raw, encoding="utf-8")
    actual_manifest, actual_records = load_export(path)
    assert actual_manifest == manifest and actual_records == records
    assert path.read_text(encoding="utf-8") == raw


def test_publication_has_histograms_without_person_outcomes_or_event_sequences():
    result = publication_summary(run(*fixture()))
    assert "by_participant" not in result
    system = result["food_pairs"]["systems"]["minilm"]
    assert "selected_ranks" not in system and "delivered_depths" not in system
    assert system["selected_rank_histogram"] == {6: 1}
    assert "selected_ranks" not in result["by_first_system"]["minilm"]["systems"]["minilm"]
