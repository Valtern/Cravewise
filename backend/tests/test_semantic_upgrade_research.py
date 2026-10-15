"""Frozen evaluation artifacts must keep paraphrases out of the opposite split."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from research.semantic_upgrade.experiment import baseline_matrix, encodings
from research.semantic_upgrade.legacy import fingerprint
from research.semantic_upgrade.metrics import evaluate, ranking_metrics
from research.semantic_upgrade.models import MODELS, ResearchEncoder
from research.semantic_upgrade.ranking import bm25, fuse, ordered, reranked
from research.semantic_upgrade.selection import configuration_hashes, validate_selection

ROOT = Path(__file__).parents[1] / "research/semantic_upgrade"


def test_fresh_benchmark_groups_and_languages_remain_separated_and_hash_bound():
    manifest = json.loads((ROOT / "query-manifest.json").read_text(encoding="utf-8"))
    groups, queries = {}, {}
    languages = set()
    for split in ("development", "held_out"):
        path = ROOT / ("queries-" + split.replace("_", "-") + ".json")
        raw = path.read_text(encoding="utf-8").encode("utf-8")
        assert hashlib.sha256(raw).hexdigest() == manifest["splits"][split]["sha256"]
        rows = json.loads(raw)["groups"]
        groups[split] = {group["id"] for group in rows}
        queries[split] = {query["id"] for group in rows for query in group["queries"]}
        assert len(groups[split]) == 24
        for group in rows:
            english = [query for query in group["queries"] if query["language"] == "en"]
            assert len(english) == 2
            assert group["recipe_scope"] in {"all", "meals"}
            assert len(group["aspects"]) >= 2
            for query in group["queries"]:
                assert query["id"].startswith(group["id"] + "-")
                assert 0 < len(query["text"]) <= 300
                languages.add(query["language"])
    assert not groups["development"] & groups["held_out"]
    assert not queries["development"] & queries["held_out"]
    assert sum(map(len, queries.values())) == 108
    assert languages == {"en", "ja", "ko", "zh"}


def test_research_fusion_and_reranking_preserve_every_eligible_candidate():
    ids = [9, 4, 8, 2, 7]
    dense = [4, 8, 9, 7, 2]
    lexical = [8, 4]
    combined = fuse(ids, dense, lexical)
    assert combined[:2] == [4, 8]
    assert set(combined) == set(ids) and len(combined) == len(ids)
    assert reranked(ids, combined, list(reversed(combined[:2]))) == [
        *reversed(combined[:2]),
        *combined[2:],
    ]
    assert fuse(ids) == ids
    with pytest.raises(ValueError):
        fuse(ids, [99])
    with pytest.raises(ValueError):
        reranked(ids, combined, [combined[-1]])


def test_research_bm25_matches_grounded_native_titles_and_preserves_ties():
    documents = {1: "冷麺 cold noodles and broth", 2: "Warm rice with vegetables", 3: "Sweet cake"}
    assert ordered(list(documents), bm25("冷麺", documents))[0] == 1
    scores = bm25("unrepresentedword", documents)
    assert ordered([3, 1, 2], scores) == [3, 1, 2]


def test_original_baseline_retains_frozen_vectors_and_encodes_new_catalog_documents():
    class FakeEncoder:
        calls = []
        manifest = {"revision": "fixture-pinned"}

        def encode(self, texts, *, query=False):
            self.calls.extend(texts)
            return np.asarray([[0, 1, *([0] * 382)] for _ in texts], dtype=np.float32)

    old = [1, *([0] * 383)]
    views = {1: {"v1": "Original recipe"}, 2: {"v1": "New source recipe"}}
    index = {fingerprint("Original recipe"): old}
    encoder, cache = FakeEncoder(), {}
    actual = baseline_matrix([1, 2], views, index, encoder, cache)
    assert actual.shape == (2, 384)
    assert actual[0].tolist() == old
    assert actual[1, 1] == 1
    assert encoder.calls == ["New source recipe"]
    assert np.array_equal(baseline_matrix([1, 2], views, index, encoder, cache), actual)
    assert encoder.calls == ["New source recipe"]


def test_held_out_requires_a_frozen_selection_matching_catalog_code_and_model_artifacts(tmp_path):
    selection = tmp_path / "selection.json"
    selection.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="hash-bound"):
        validate_selection(selection, "a" * 64, tmp_path)
    for name in ("minilm_v1", "multilingual_e5", "cross_encoder", "bge_small_en"):
        directory = tmp_path / name
        directory.mkdir()
        (directory / "manifest.json").write_text("{}", encoding="utf-8")
    decision = {
        "policy": "semantic-selection-v1",
        "chosen_system": "e5_rrf",
        "tuning_complete": True,
        "snapshot_sha256": "a" * 64,
        "configuration_hashes": configuration_hashes(tmp_path),
        "development_judgments_sha256": "b" * 64,
        "development_pool_sha256": "c" * 64,
    }
    selection.write_text(json.dumps(decision), encoding="utf-8")
    assert validate_selection(selection, "a" * 64, tmp_path) == decision
    with pytest.raises(ValueError, match="hash-bound"):
        validate_selection(selection, "d" * 64, tmp_path)
    (tmp_path / "multilingual_e5/manifest.json").write_text('{"changed":true}', encoding="utf-8")
    with pytest.raises(ValueError, match="hash-bound"):
        validate_selection(selection, "a" * 64, tmp_path)


def test_blinded_metrics_require_judged_results_and_distinguish_partial_from_useful_matches():
    actual = ranking_metrics([1, 2, 3, 4, 5], {1: 3, 2: 2, 3: 1, 4: 0, 5: 0})
    assert actual == {"ndcg5": 1.0, "precision5": 0.4, "full_match_precision5": 0.2, "mrr10": 1.0}
    assert ranking_metrics([3, 4, 5], {1: 3, 2: 2, 3: 1, 4: 0, 5: 0})["precision5"] == 0
    with pytest.raises(ValueError, match="blinded judgment"):
        ranking_metrics([1, 2], {1: 3})


@pytest.mark.parametrize("pooling,expected", [("cls", [0.6, 0.8]), ("mean", [1, 0])])
def test_research_encoder_obeys_publisher_pooling_and_ignores_padding(pooling, expected):
    encoder = ResearchEncoder.__new__(ResearchEncoder)
    encoder.manifest = {"pooling": pooling, "query_prefix": "", "document_prefix": ""}
    encoder.inputs = {"input_ids", "attention_mask", "token_type_ids"}
    encoder.tokenizer = SimpleNamespace(
        encode_batch=lambda texts: [
            SimpleNamespace(ids=[1, 2, 0], attention_mask=[1, 1, 0], type_ids=[0, 0, 0])
            for _ in texts
        ]
    )
    hidden = np.asarray([[[3, 4], [7, -4], [100, 100]]], dtype=np.float32)
    encoder.session = SimpleNamespace(run=lambda outputs, inputs: [hidden])
    actual = encoder.encode(["sentence"])
    np.testing.assert_allclose(actual, [expected], atol=1e-6)
    assert actual.dtype == np.float32


def test_bge_publisher_pin_and_query_only_instruction():
    spec = MODELS["bge_small_en"]
    assert spec["repo"] == "BAAI/bge-small-en-v1.5"
    assert spec["revision"] == "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
    assert spec["artifact"] == "onnx/model.onnx"
    assert spec["pooling"] == "cls"
    assert spec["query_prefix"] == "Represent this sentence for searching relevant passages: "
    assert spec["document_prefix"] == ""
    assert spec["max_length"] == 256
    encoder = ResearchEncoder.__new__(ResearchEncoder)
    encoder.manifest = spec
    captured = []
    encoder._run = lambda texts: captured.extend(texts)
    encoder.encode(["soup"], query=True)
    encoder.encode(["soup"])
    assert captured == [spec["query_prefix"] + "soup", "soup"]


def test_embedding_cache_binds_artifacts_preprocessing_and_query_mode():
    class FakeEncoder:
        def __init__(self, revision):
            self.manifest = {"revision": revision, "query_prefix": "query: ", "pooling": "mean"}
            self.calls = []

        def encode(self, texts, *, query=False):
            self.calls.append((texts, query))
            return np.asarray([[1, *([0] * 383)] for _ in texts], dtype=np.float32)

    cache = {}
    first = FakeEncoder("one")
    encodings(first, cache, "friendly-name", ["same text"])
    encodings(first, cache, "friendly-name", ["same text"])
    assert len(first.calls) == 1
    same = FakeEncoder("one")
    encodings(same, cache, "friendly-name", ["same text"])
    assert same.calls == []
    changed = FakeEncoder("two")
    encodings(changed, cache, "friendly-name", ["same text"])
    assert len(changed.calls) == 1
    encodings(changed, cache, "friendly-name", ["same text"], query=True)
    assert len(changed.calls) == 2
    changed.manifest["query_prefix"] = "other: "
    encodings(changed, cache, "friendly-name", ["same text"], query=True)
    assert len(changed.calls) == 3


@pytest.mark.parametrize("overrides", [{"g1-typo": 0}, {"g1-en1": True}, {"g1-en1": 4}])
def test_metrics_reject_unknown_or_invalid_query_specific_grades(overrides):
    rankings = {
        "split": "development",
        "systems": ["minilm_current"],
        "results": [
            {
                "id": "g1-en1",
                "group": "g1",
                "language": "en",
                "kind": "fixture",
                "eligible": 1,
                "rankings": {"minilm_current": [1]},
            }
        ],
    }
    labels = {
        "evidence_class": "fixture-only",
        "systems_and_rankings_inspected": False,
        "held_out_inspected": False,
        "judgments": [
            {"group": "g1", "recipe_id": 1, "grade_0_to_3": 3, "query_grades": overrides}
        ],
    }
    with pytest.raises(ValueError, match="query-specific"):
        evaluate(rankings, labels)
