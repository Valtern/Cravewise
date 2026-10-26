"""Offline invariants and native CPU checks; no human records, GPU or network."""

import copy
import os
import subprocess
from pathlib import Path
from threading import Event

import pytest

from research.cpu_distillation.audit import prepare as prepare_audit
from research.cpu_distillation.cpu import peak_ram
from research.cpu_distillation.data import (
    STYLES,
    digest,
    read,
    recipe_groups,
    validate_queries,
    write,
)
from research.cpu_distillation.evaluate import metric
from research.cpu_distillation.lifecycle import Lease, expired
from research.cpu_distillation.models import expected, permutation
from research.cpu_distillation.reproduce import equivalent, verify
from research.cpu_distillation.search import refine
from research.cpu_distillation.train import examples, validate_artifact, validate_audit


def test_grouping_keeps_title_variants_and_duplicate_evidence_together():
    documents = {
        "1": {
            "name": "Traditional tomato soup",
            "semantic_text": "tomato onion simmer blend serve",
        },
        "2": {
            "name": "Tomato soup (family version)",
            "semantic_text": "tomato onion heat blend serve",
        },
        "3": {"name": "Rice", "semantic_text": "rice wash boil drain"},
        "4": {"name": "Rice duplicate", "semantic_text": "rice wash boil drain"},
    }
    groups = recipe_groups(documents)
    assert groups[1] == groups[2] and groups[3] == groups[4]
    assert groups[1] != groups[3]


def test_drafting_styles_are_disjoint_across_all_splits():
    collections = [set(value) for value in STYLES.values()]
    assert sum(map(len, collections)) == len(set.union(*collections))


@pytest.mark.parametrize("corruption", ["empty", "invented", "missing", "wrong_style"])
def test_source_support_and_complete_style_coverage_are_required(corruption):
    seeds = [
        {
            "anchor_id": 1,
            "split": "train",
            "styles": STYLES["train"],
            "group": "family",
            "evidence": "Simmer the lentils.",
        }
    ]
    rows = [
        {
            "style": style,
            "text": "Warm lentils simmered for dinner",
            "conditions": [{"claim": "Simmering", "quote": "Simmer the lentils."}],
        }
        for style in STYLES["train"]
    ]
    if corruption == "empty":
        rows[0]["conditions"][0]["quote"] = ""
    elif corruption == "invented":
        rows[0]["conditions"][0]["quote"] = "Serve chilled."
    elif corruption == "missing":
        rows.pop()
    else:
        rows[0]["style"] = "meal_scenario"
    with pytest.raises(ValueError):
        validate_queries(
            [{"anchor_id": 1, "queries": rows}], seeds, {"1": {"evidence_sha256": "public-source"}}
        )


def test_teacher_distributions_are_actual_four_class_labels_not_arbitrary_confidence():
    assert expected([1, 0, 0, 0]) == 1
    assert expected([0, 0, 0, 1]) == 0
    assert expected([0, 1, 0, 0]) == pytest.approx(2 / 3)
    for invalid in ([1, 0], [0.5] * 4, [float("nan"), 0, 0, 1], [-1, 0, 1, 1]):
        with pytest.raises(ValueError):
            expected(invalid)


def test_reranking_preserves_authoritative_membership_stable_ties_and_tail():
    order = [17, 4, 93, 8]
    assert permutation(order, {17: 0.5, 4: 0.5}, limit=2) == order
    assert permutation(order, {17: 0, 4: 1}, limit=2) == [4, 17, 93, 8]
    assert permutation([], {}) == []
    for scores in ({17: 1, 999: 2}, {17: float("inf"), 4: 1}, {17: 1}):
        with pytest.raises(ValueError):
            permutation(order, scores, limit=2)


def test_training_rejects_heldout_negative_recipes_and_unauthorized_sources():
    queries = [{"id": "train-1", "text": "warm lentil soup", "split": "train"}]
    labels = {"train-1": {"labels": {"1": [1, 0, 0, 0], "2": [0, 0, 0, 1]}}}
    docs = {
        str(i): {
            "source": "basedcooking",
            "split": "train",
            "evidence": "public soup",
            "semantic_text": "public soup",
        }
        for i in [1, 2]
    }
    rows, triples = examples(labels, queries, docs, "train", [])
    assert len(rows) == 2 and len(triples) == 1
    for field, value in [("split", "test"), ("split", "validation"), ("source", "private")]:
        corrupted = copy.deepcopy(docs)
        corrupted["2"][field] = value
        with pytest.raises(ValueError):
            examples(labels, queries, corrupted, "train", [])


def test_validation_never_uses_test_recipe_labels():
    with pytest.raises(ValueError, match="Test recipe"):
        examples(
            {"v": {"labels": {"1": [1, 0, 0, 0]}}},
            [{"id": "v", "text": "soup", "split": "validation"}],
            {"1": {"split": "test", "source": "basedcooking"}},
            "validation",
            [],
        )


def test_incomplete_mismatched_or_test_teacher_artifacts_cannot_train():
    queries = [{"id": "train-1", "split": "train"}]
    documents = {"1": {"evidence": "public"}}
    valid = {
        "complete": True,
        "results": {"train-1": {}},
        "queries_sha256": digest(queries),
        "documents_sha256": digest(documents),
    }
    validate_artifact(valid, queries, documents)
    for patch in [
        {"complete": False},
        {"results": {}},
        {"queries_sha256": "wrong"},
        {"documents_sha256": "wrong"},
    ]:
        with pytest.raises(ValueError):
            validate_artifact({**valid, **patch}, queries, documents)
    with pytest.raises(ValueError, match="Test queries"):
        validate_artifact(valid, [{"id": "test-1", "split": "test"}], documents)


def test_busy_work_cannot_extend_maximum_lease_and_idle_work_does_not_keep_gpu():
    assert not expired(599, 0, 0, False)
    assert expired(600, 0, 0, False)
    assert not expired(1000, 0, 0, True)
    assert expired(2700, 0, 2600, True)
    assert not expired(1700, 0, 1690, False)


def test_metrics_require_real_top_five_labels_and_use_full_vs_partial_separately():
    labels = {str(i): [int(c == i - 1) for c in range(4)] for i in range(1, 5)}
    labels["5"] = [0, 0, 0, 1]
    result = metric([1, 2, 3, 4, 5], labels)
    assert result["useful_p5"] == 0.4
    assert result["complete_p5"] == 0.2
    assert result["pooled_ndcg5"] == 1.0
    with pytest.raises(ValueError, match="Unjudged"):
        metric([1, 2, 3, 4, 999], labels)


def test_independent_lease_invokes_release_without_any_followup_activity():
    released = Event()
    lease = Lease(released.set, maximum=0)
    try:
        assert released.wait(7)
    finally:
        lease.stopped.set()


@pytest.mark.skipif(os.name == "nt", reason="Native Bash lifecycle tested in Linux CI")
@pytest.mark.parametrize("allocation_fails", [False, True])
def test_outer_lease_stops_and_checks_assignments_on_success_or_failure(tmp_path, allocation_fails):
    executable = tmp_path / "fake-colab"
    log = tmp_path / "commands"
    executable.write_text(
        '#!/bin/sh\necho "$*" >> "$CRAVEWISE_COMMAND_LOG"\n'
        'if [ "$3" = new ] && [ "$CRAVEWISE_FAIL_NEW" = 1 ]; then exit 7; fi\n'
    )
    executable.chmod(0o700)
    script = Path(__file__).parents[1] / "research/cpu_distillation/lease.sh"
    result = subprocess.run(
        ["bash", str(script)],
        input="quit\n",
        text=True,
        capture_output=True,
        env={
            **os.environ,
            "CRAVEWISE_COLAB_BIN": str(executable),
            "CRAVEWISE_COMMAND_LOG": str(log),
            "CRAVEWISE_FAIL_NEW": str(int(allocation_fails)),
        },
        timeout=10,
        check=False,
    )
    commands = log.read_text().splitlines()
    assert result.returncode == (7 if allocation_fails else 0)
    assert commands[2].endswith("--gpu A100")
    assert " stop -s cravewise-student-a100-20261022" in commands[-3]
    assert commands[-2:] == ["--auth oauth2 sessions", "--auth oauth2 usage"]


@pytest.mark.parametrize("order", [[], [7, 9]])
def test_cpu_prototype_does_not_call_model_on_empty_or_guarded_requests(order):
    class MustNotRun:
        def encode(self, *args):
            raise AssertionError("Guarded input reached student")

        scores = encode

    assert refine({"baseline_order": order, "gpu_input": None}, "bi", MustNotRun(), {}) == order


def test_fitting_requires_a_source_supported_audit_bound_to_actual_teacher_output():
    artifact = {"results": {"train-1": {"labels": {"7": [1, 0, 0, 0]}}}}
    documents = {"7": {"evidence": "Public soup is simmered."}}
    audit = {
        "teacher_sha256": "observed-artifact",
        "cases": [
            {
                "qid": "train-1",
                "rid": 7,
                "grade": "A",
                "reason": "The method explicitly simmers the soup.",
                "quotes": ["soup is simmered"],
                "decision": "retain",
            }
        ],
        "excluded": [],
    }
    validate_audit(audit, artifact, documents, "observed-artifact", minimum=1)
    for mutation in ["stale", "invented_quote", "unreviewed_exclusion"]:
        invalid = copy.deepcopy(audit)
        if mutation == "stale":
            invalid["teacher_sha256"] = "other"
        elif mutation == "invented_quote":
            invalid["cases"][0]["quotes"] = ["Serve cold."]
        else:
            invalid["excluded"] = [["train-1", 7]]
        with pytest.raises(ValueError):
            validate_audit(invalid, artifact, documents, "observed-artifact", minimum=1)


def test_peak_process_ram_reads_the_actual_native_process_on_this_platform():
    assert peak_ram() > 1024 * 1024


def test_audit_selection_is_repeatable_and_never_requires_teacher_predictions(tmp_path):
    documents = {
        str(i): {
            "source": "basedcooking",
            "split": "train",
            "name": f"Public recipe {i}",
            "evidence": "Public source evidence",
            "source_url": "https://example.com/recipe",
        }
        for i in range(1, 49)
    }
    queries = [
        {
            "id": f"train-{i}-{j}",
            "split": "train",
            "group": str(i),
            "anchor_id": i,
            "text": "public synthetic food craving",
        }
        for i in range(1, 49)
        for j in range(3)
    ]
    payload = {
        "documents": documents,
        "queries": queries,
        "baseline_orders": {q["id"]: [q["anchor_id"], q["anchor_id"] % 48 + 1] for q in queries},
    }
    write(tmp_path / "payload.json.gz", payload)
    prepare_audit(tmp_path)
    first = (tmp_path / "audit-blind.json").read_bytes()
    rows = read(tmp_path / "audit-blind.json")["cases"]
    assert len(rows) == 24 and len({r["qid"].split("-")[1] for r in rows}) == 24
    assert sum(r["role"] == "anchor" for r in rows) == 12
    assert all("probabilities" not in row and "grade" not in row for row in rows)
    prepare_audit(tmp_path)
    assert (tmp_path / "audit-blind.json").read_bytes() == first


def test_published_public_artifacts_recompute_metrics_and_fitting_boundaries(capsys):
    verify()
    assert "'metrics_reproduced': True" in capsys.readouterr().out


def test_metric_reproduction_allows_only_roundoff_and_keeps_counts_exact():
    equivalent({"value": [0.7], "count": 48}, {"value": [0.7 + 3e-16], "count": 48})
    for changed in [
        {"value": [0.70001], "count": 48},
        {"value": [0.7], "count": 49},
        {"value": [float("nan")], "count": 48},
    ]:
        with pytest.raises(ValueError):
            equivalent({"value": [0.7], "count": 48}, changed)
