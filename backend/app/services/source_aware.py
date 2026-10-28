"""Bounded opt-in source reranking. Ordinary and eligibility remain authoritative."""

import base64
import gzip
import hashlib
import io
import json
import logging
import math
import threading
import time
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path

import numpy as np

from app.core.config import BACKEND_DIR
from app.core.settings import get_settings
from app.services import semantic
from app.services.source_evidence import REPRESENTATION, context, fingerprint, hypothesis
from app.services.source_nli import MODEL_REVISION, NliScorer

POLICY = "ordered-context-nli-head8-v1"
INDEX_PATH = BACKEND_DIR / "app/data/source_aware_index.json.gz"
INDEX_SHA256 = "6218315124fb92d6477e7b770c06e2f0b6eaa3d77d3df77da21a4c7bc52a22be"
logger = logging.getLogger(__name__)


class BusyError(RuntimeError):
    pass


class SourceAwareEngine:
    def __init__(self, model_directory, index_path=INDEX_PATH):
        with index_path.open("rb") as source:
            raw = source.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise ValueError("Compressed source index exceeds bound")
        if hashlib.sha256(raw).hexdigest() != INDEX_SHA256:
            raise ValueError("Source index checksum mismatch")
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            expanded = stream.read(32 * 1024 * 1024 + 1)
        if len(expanded) > 32 * 1024 * 1024:
            raise ValueError("Source index exceeds bound")
        data = json.loads(expanded)
        if (
            data["representation"] != REPRESENTATION
            or data["model_revision"] != semantic.MODEL_REVISION
        ):
            raise ValueError("Stale source index configuration")
        self.records = data["records"]
        self.vectors = np.frombuffer(
            base64.b64decode(data["vectors"], validate=True), dtype="<f4"
        ).reshape(-1, 384)
        if not np.isfinite(self.vectors).all() or len(self.records) > 10000:
            raise ValueError("Invalid source vectors")
        if not len(self.vectors) or not np.allclose(
            np.linalg.norm(self.vectors, axis=1), 1, atol=1e-4
        ):
            raise ValueError("Invalid source vector norms")
        for key, record in self.records.items():
            text = record["text"]
            if key != fingerprint(text) or not 0 < len(text) <= 40000:
                raise ValueError("Invalid indexed source")
            if not record["windows"] or not 0 < record["overview_end"] <= len(text):
                raise ValueError("Invalid source overview")
            ranges = [record["ending"], *(w[:2] for w in record["windows"])]
            if any(not 0 <= a < b <= len(text) for a, b in ranges):
                raise ValueError("Invalid source window bounds")
            if any(not 0 <= w[2] < len(self.vectors) for w in record["windows"]):
                raise ValueError("Invalid source vector reference")
        self.scorer = NliScorer(Path(model_directory))
        self.lock = threading.Lock()
        self.cache = OrderedDict()

    def rank(self, query, order, documents, base_scores):
        if not self.lock.acquire(blocking=False):
            raise BusyError("Source worker already in use")
        options = self.scorer.ort.RunOptions()
        budget = get_settings().experimental_search_budget_seconds
        deadline = time.monotonic() + budget
        timer = threading.Timer(budget, setattr, args=(options, "terminate", True))
        timer.daemon = True
        timer.start()
        try:
            hashes = {rid: fingerprint(documents[rid]) for rid in order}
            if any(key not in self.records for key in hashes.values()):
                raise ValueError("Changed source evidence")
            key = hashlib.sha256(
                json.dumps(
                    [
                        POLICY,
                        MODEL_REVISION,
                        query,
                        [(r, hashes[r], base_scores[r]) for r in order],
                    ],
                    ensure_ascii=False,
                ).encode()
            ).hexdigest()
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
            vector = semantic.query_vector(query)
            affinity, best = {}, {}
            for rid in order:
                record = self.records[hashes[rid]]
                rows = [w[2] for w in record["windows"]]
                scores = self.vectors[rows] @ vector
                best[rid] = int(np.argmax(scores))
                affinity[rid] = float(scores[best[rid]])
            # Complementary discovery within the SAME feasible set. This lexical
            # count only discovers candidates; it does not assign culinary facts.
            from app.services.semantic import lexical_score

            positions = {rid: i for i, rid in enumerate(order)}
            sparse = sorted(
                order, key=lambda r: (-lexical_score(query, documents[r]), positions[r])
            )[:1]
            contextual = sorted(order, key=lambda r: (-round(affinity[r], 6), positions[r]))[:1]
            # Eight bounded passages fit the measured CPU envelope; this is
            # intentionally a narrow head correction, not exhaustive inference.
            head = list(dict.fromkeys([*order[:6], *sparse, *contextual]))[:8]
            texts = [context(self.records[hashes[r]], best[r]) for r in head]
            probabilities = self.scorer.score(
                texts, [hypothesis(query)] * len(head), deadline=deadline, run_options=options
            )
            scores = {}
            for rid, (contra, entail, neutral) in zip(head, probabilities, strict=True):
                # Neutral contributes zero: absent support is not contradiction.
                signal = 0.0 if neutral >= max(contra, entail) else entail - contra
                scores[rid] = base_scores[rid] + 0.20 * signal
            ranked = sorted(head, key=lambda r: (-round(scores[r], 6), positions[r]))
            remaining = [r for r in order if r not in scores]
            priorities = {r: 1 + scores[r] for r in head} | dict.fromkeys(remaining, 0.0)
            if time.monotonic() >= deadline:
                raise TimeoutError("Source inference budget exhausted")
            result = (ranked + remaining, priorities)
            self.cache[key] = result
            while len(self.cache) > 32:
                self.cache.popitem(last=False)
            return result
        except Exception:
            if time.monotonic() >= deadline:
                raise TimeoutError("Source inference budget exhausted") from None
            raise
        finally:
            timer.cancel()
            self.lock.release()


class _Loader:
    def __init__(self):
        self.engine = None
        self.failed = False
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._load, daemon=True, name="source-model-load")
        self.thread.start()

    def _load(self):
        try:
            self.engine = SourceAwareEngine(Path(get_settings().experimental_search_model_dir))
        except Exception:
            self.failed = True
            logger.warning("Experimental source search unavailable; retaining Ordinary")
        finally:
            self.ready.set()


_loader_lock = threading.Lock()


@lru_cache(maxsize=1)
def _loader():
    return _Loader()


def get_engine():
    with _loader_lock:
        load = _loader()
    return load.engine


def refine(feasible, query, documents):
    if not get_settings().experimental_search_enabled:
        return feasible, "disabled"
    try:
        engine = get_engine()
        if engine is None:
            with _loader_lock:
                state = _loader()
            return feasible, "unavailable" if state.failed else "loading"
        order = [r.id for r in feasible]
        scores = {r.id: r.craving.cosine for r in feasible}
        ranked, priorities = engine.rank(query, order, documents, scores)
        if (
            len(ranked) != len(order)
            or set(ranked) != set(order)
            or set(priorities) != set(order)
            or any(not math.isfinite(x) for x in priorities.values())
        ):
            raise ValueError("Source ranker changed membership or emitted invalid values")
        by_id = {r.id: r for r in feasible}
        result = []
        for rid in ranked:
            item = by_id[rid]
            evidence = item.craving.model_copy(
                update={
                    "model": "MiniLM-context+NLI-MiniLM2-int8",
                    "policy": POLICY,
                    "score": priorities[rid],
                    "representation_sha256": fingerprint(documents[rid]),
                }
            )
            result.append(item.model_copy(update={"craving": evidence}))
        return result, None
    except BusyError:
        return feasible, "busy"
    except TimeoutError:
        return feasible, "timeout"
    except Exception:
        logger.warning("Experimental source search failed; retaining Ordinary")
        return feasible, "unavailable"
