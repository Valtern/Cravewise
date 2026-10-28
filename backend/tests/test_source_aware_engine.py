"""Exercise real serialized source context and bounded ranking without model acquisition."""

import base64
import gzip
import hashlib
import json
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

from app.services import source_aware as module
from app.services import source_evidence as evidence
from app.services import source_nli


def test_source_fingerprint_does_not_depend_on_database_relationship_order():
    from test_recommendations import meal, requirement

    first, second = requirement("chicken"), requirement("rice", optional=True)
    first.ingredient.id, second.ingredient.id = 10, 2
    recipe = meal([first, second])
    before = evidence.source_text(recipe)
    recipe.ingredients = [second, first]
    assert evidence.source_text(recipe) == before
    assert "Optional: rice" in before and before.index("chicken") < before.index("rice")


@pytest.fixture
def engine(tmp_path, monkeypatch):
    text = "Chicken. Ingredients: chicken. Preparation: fry chicken. Serve hot."
    key = evidence.fingerprint(text)
    vector = np.zeros((1, 384), dtype="<f4")
    vector[0, 0] = 1
    record = {
        "text": text,
        "tokens": 20,
        "windows": [[0, len(text), 0]],
        "overview_end": 8,
        "ending": [45, len(text)],
    }
    data = {
        "representation": evidence.REPRESENTATION,
        "model_revision": module.semantic.MODEL_REVISION,
        "records": {key: record},
        "vectors": base64.b64encode(vector.tobytes()).decode(),
    }
    path = tmp_path / "index.gz"
    raw = gzip.compress(json.dumps(data).encode())
    path.write_bytes(raw)
    monkeypatch.setattr(module, "INDEX_SHA256", hashlib.sha256(raw).hexdigest())

    class Scorer:
        ort = SimpleNamespace(RunOptions=lambda: SimpleNamespace(terminate=False))
        calls = 0

        def score(self, premises, hypotheses, **kwargs):
            self.calls += 1
            return [[0.1, 0.2, 0.7] for _ in premises]  # Unknown adds no penalty.

    monkeypatch.setattr(module, "NliScorer", lambda _: Scorer())
    monkeypatch.setattr(module.semantic, "query_vector", lambda _: vector[0])
    monkeypatch.setattr(
        module, "get_settings", lambda: SimpleNamespace(experimental_search_budget_seconds=0.5)
    )
    instance = module.SourceAwareEngine(tmp_path, path)
    return instance, text, path, data


def test_unknown_retains_cosine_ties_and_cache_includes_scores(engine):
    model, text, _, _ = engine
    args = ("crispy chicken", [1, 2], {1: text, 2: text})
    assert model.rank(*args, {1: 0.5, 2: 0.5})[0] == [1, 2]
    model.rank(*args, {1: 0.5, 2: 0.5})
    assert model.scorer.calls == 1
    assert model.rank(*args, {1: 0.1, 2: 0.5})[0] == [2, 1]
    assert model.scorer.calls == 2


def test_cache_is_bounded_and_changed_source_rejected(engine):
    model, text, _, _ = engine
    for i in range(35):
        model.rank(f"chicken {i}", [1], {1: text}, {1: 0.5})
    assert len(model.cache) == 32
    with pytest.raises(ValueError, match="Changed source"):
        model.rank("chicken", [1], {1: text + " changed"}, {1: 0.5})


def test_one_worker_rejects_concurrent_work_and_releases_after_error(engine):
    model, text, _, _ = engine
    model.lock.acquire()
    try:
        with pytest.raises(module.BusyError):
            model.rank("chicken", [1], {1: text}, {1: 0.5})
    finally:
        model.lock.release()
    with pytest.raises(ValueError):
        model.rank("chicken", [1], {1: "stale"}, {1: 0.5})
    assert model.rank("chicken", [1], {1: text}, {1: 0.5})[0] == [1]


def test_timer_cancels_inference_and_releases_worker(engine, monkeypatch):
    model, text, _, _ = engine
    monkeypatch.setattr(
        module, "get_settings", lambda: SimpleNamespace(experimental_search_budget_seconds=0.02)
    )

    def until_cancelled(*args, run_options, **kwargs):
        end = time.monotonic() + 1
        while not run_options.terminate and time.monotonic() < end:
            threading.Event().wait(0.002)
        assert run_options.terminate
        raise RuntimeError("cancelled")

    monkeypatch.setattr(model.scorer, "score", until_cancelled)
    with pytest.raises(TimeoutError):
        model.rank("chicken", [1], {1: text}, {1: 0.5})
    assert model.lock.acquire(blocking=False)
    model.lock.release()
    assert not model.cache


def test_serialized_long_context_keeps_order_and_end():
    text = "Overview. " + "First boil noodles. " * 50 + "Drain fully. Serve cold."
    record = {
        "text": text,
        "tokens": 500,
        "overview_end": 10,
        "windows": [[0, 90, 0], [350, 490, 1]],
        "ending": [950, len(text)],
    }
    restored = json.loads(json.dumps(record))
    first = evidence.context(restored, 0)  # Same start as overview, formerly list/tuple bug.
    middle = evidence.context(restored, 1)
    assert first.index("First boil") < first.index("Serve cold")
    assert "intervening source omitted" in middle and "Serve cold" in middle
    assert evidence.fingerprint(text) != evidence.fingerprint(text + ".")


@pytest.mark.parametrize("mutation", ["checksum", "fingerprint", "range", "vector", "revision"])
def test_corrupt_index_is_rejected_before_model_load(engine, monkeypatch, mutation):
    _, _, path, data = engine
    record = next(iter(data["records"].values()))
    if mutation == "fingerprint":
        record["text"] += " changed"
    elif mutation == "range":
        record["windows"][0][1] = 999999
    elif mutation == "vector":
        record["windows"][0][2] = 99999
    elif mutation == "revision":
        data["model_revision"] = "stale"
    raw = gzip.compress(json.dumps(data).encode())
    path.write_bytes(raw)
    if mutation != "checksum":
        monkeypatch.setattr(module, "INDEX_SHA256", hashlib.sha256(raw).hexdigest())
    else:
        path.write_bytes(raw + b"corrupt")
    monkeypatch.setattr(module, "NliScorer", lambda _: pytest.fail("model loaded"))
    with pytest.raises(ValueError):
        module.SourceAwareEngine(path.parent, path)


def test_nli_refuses_truncation_and_past_deadline():
    scorer = object.__new__(source_nli.NliScorer)
    scorer.tokenizer = SimpleNamespace(encode_batch=lambda _: [SimpleNamespace(ids=[1] * 513)])
    with pytest.raises(ValueError, match="window"):
        scorer.score(["source"], ["query"], deadline=time.monotonic() + 1, run_options=None)
    with pytest.raises(TimeoutError):
        scorer.score(["source"], ["query"], deadline=0, run_options=None)


def test_cold_loader_is_single_background_attempt(monkeypatch):
    entered, release = threading.Event(), threading.Event()
    calls = []

    def construct(*args):
        calls.append(1)
        entered.set()
        assert release.wait(2)
        raise ValueError("private")

    monkeypatch.setattr(module, "SourceAwareEngine", construct)
    monkeypatch.setattr(
        module, "get_settings", lambda: SimpleNamespace(experimental_search_model_dir="unused")
    )
    module._loader.cache_clear()
    try:
        assert module.get_engine() is None
        assert entered.wait(1)
        assert module.get_engine() is None
        assert len(calls) == 1
        release.set()
        assert module._loader().ready.wait(1)
        assert module._loader().failed and module.get_engine() is None
        assert len(calls) == 1
    finally:
        release.set()
        module._loader.cache_clear()
