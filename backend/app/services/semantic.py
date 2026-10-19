"""Local, bounded craving retrieval. This module never determines eligibility."""

import gzip
import hashlib
import json
import logging
import math
import re
from functools import lru_cache
from pathlib import Path
from threading import Lock

from app.core.config import BACKEND_DIR, get_settings

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
REPRESENTATION = "recipe-evidence-v1"
MODEL_FILES = {
    "model.onnx": (
        "onnx/model_quint8_avx2.onnx",
        "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
    ),
    "tokenizer.json": (
        "tokenizer.json",
        "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    ),
}
INDEX_PATH = BACKEND_DIR / "app/data/semantic_vectors.json.gz"
logger = logging.getLogger(__name__)
_encoder_lock = Lock()
_pipeline_lock = Lock()
STOP = set(
    "i want would like something a an the to eat meal food please for with and that is it".split()
)
VAGUE = {"good", "nice", "tasty", "yummy", "anything", "whatever", "dinner", "lunch"}
RESTRICTION = re.compile(r"\b(no|without|avoid|allerg\w*|vegan|vegetarian)\b|\b\w+[- ]free\b", re.I)


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.casefold())) - STOP


def query_status(query: str) -> str | None:
    if not query:
        return "empty"
    if RESTRICTION.search(query):
        return "restriction_guidance"
    if not tokens(query) - VAGUE:
        return "vague"
    return None


def recipe_text(recipe) -> str:
    """Grounded fields only; imported descriptions are mostly pricing boilerplate."""
    names = sorted({line.ingredient.normalized_name for line in recipe.ingredients})
    method = re.split(
        r"(?m)^\s*(?:Adapted from Wikibooks contributors:|Source:|Source publication:|License:)",
        recipe.instructions,
        maxsplit=1,
    )[0].strip()
    return (f"{recipe.name}. Ingredients: {', '.join(names)}. Preparation: {method}")[:6000]


def fingerprint(text: str) -> str:
    return hashlib.sha256((REPRESENTATION + "\n" + text).encode()).hexdigest()


def lexical_score(query: str, document: str) -> float:
    wanted = tokens(query)
    return len(wanted & tokens(document)) / max(1, len(wanted))


class Encoder:
    """One shared ONNX CPU session. No Hugging Face client or runtime HTTP."""

    def __init__(self, directory: Path):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for name, (_, expected) in MODEL_FILES.items():
            if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
                raise ValueError("Semantic model checksum mismatch")
        self.np = np
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(directory / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self.lock = Lock()

    def encode(self, texts: list[str]):
        np = self.np
        # Tokenizer padding configuration is mutable; serialize bounded inference.
        with self.lock:
            encoded = self.tokenizer.encode_batch(texts)
            inputs = {
                "input_ids": np.array([e.ids for e in encoded], dtype=np.int64),
                "attention_mask": np.array([e.attention_mask for e in encoded], dtype=np.int64),
                "token_type_ids": np.array([e.type_ids for e in encoded], dtype=np.int64),
            }
            output = self.session.run(None, inputs)[0]
        mask = inputs["attention_mask"][..., None]
        pooled = (output * mask).sum(axis=1) / mask.sum(axis=1).clip(min=1)
        return (pooled / np.linalg.norm(pooled, axis=1, keepdims=True).clip(min=1e-9)).astype(
            np.float32
        )


def get_encoder() -> Encoder | None:
    with _encoder_lock:
        return _load_encoder()


@lru_cache(maxsize=1)
def _load_encoder() -> Encoder | None:
    if not get_settings().semantic_enabled:
        return None
    try:
        return Encoder(Path(get_settings().semantic_model_dir))
    except Exception:
        # No query, ingredient preferences, paths or provider errors in logs.
        logger.warning("Semantic encoder unavailable; using Phase 1 ranking")
        return None


@lru_cache(maxsize=128)
def query_vector(query: str):
    encoder = get_encoder()
    if encoder is None:
        raise RuntimeError("Semantic encoder unavailable")
    return encoder.encode([query])[0]


@lru_cache(maxsize=1)
def load_vectors() -> dict:
    data = json.loads(gzip.decompress(INDEX_PATH.read_bytes()))
    if data["model_revision"] != MODEL_REVISION or data["representation"] != REPRESENTATION:
        raise ValueError("Incompatible semantic index")
    return data["vectors"]


def score_documents(query: str, documents: list[str]) -> list[tuple[float, float]]:
    """Require a matching vector for every candidate; stale catalogs fall back safely."""
    import numpy as np

    index = load_vectors()
    rows = np.array([index[fingerprint(document)] for document in documents], dtype=np.float32)
    if rows.shape != (len(documents), 384) or not np.isfinite(rows).all():
        raise ValueError("Invalid semantic index")
    vector = query_vector(query)
    dense = np.einsum("ij,j->i", rows, vector)
    if not np.isfinite(dense).all():
        raise ValueError("Invalid semantic scores")
    return [
        (round(float(score), 6), round(lexical_score(query, document), 6))
        for score, document in zip(dense, documents, strict=True)
    ]


def verifier_enabled() -> bool:
    return get_settings().semantic_verifier_enabled


def get_craving_pipeline():
    with _pipeline_lock:
        return _load_craving_pipeline()


@lru_cache(maxsize=1)
def _load_craving_pipeline():
    try:
        from app.services.craving_pipeline import load_pipeline

        settings = get_settings()
        return load_pipeline(
            Path(settings.semantic_reranker_dir), Path(settings.semantic_verifier_dir)
        )
    except Exception:
        logger.warning("Source verifier unavailable; retaining MiniLM ranking")
        return None


def _refine(ranked, query, evidence):
    try:
        order = [item.id for item in ranked]
        names = {item.id: item.name for item in ranked}
        pipeline = get_craving_pipeline()
        if pipeline is None:
            return ranked
        refined, priorities = pipeline.rank(query, order, evidence, names)
        if (
            len(refined) != len(order)
            or set(refined) != set(order)
            or set(priorities) != set(order)
        ):
            raise ValueError("Verifier changed feasible membership")
        if any(not math.isfinite(value) for value in priorities.values()):
            raise ValueError("Invalid verifier priority")
        by_id = {item.id: item for item in ranked}
        result = []
        for rid in refined:
            item = by_id[rid]
            craving = item.craving.model_copy(
                update={
                    "model": "MiniLM+Qwen3-0.6B+Qwen3-4B",
                    "policy": "source-verified-top20-v1",
                    "score": priorities[rid],
                    "representation_sha256": hashlib.sha256(evidence[rid].encode()).hexdigest(),
                }
            )
            result.append(item.model_copy(update={"craving": craving}))
        return result
    except Exception:
        logger.warning("Source verifier unavailable; retaining MiniLM ranking")
        return ranked


def rank_feasible(
    feasible: list,
    documents: dict[int, str],
    query: str,
    *,
    rerank_documents=None,
) -> tuple[list, str]:
    """Stable semantic priority; the incoming Phase 1 order resolves score ties."""
    status = query_status(query)
    if status:
        return feasible, status
    if not feasible:
        return feasible, "no_candidates"
    try:
        texts = [documents[item.id] for item in feasible]
        scores = score_documents(query, texts)
        status = "weak_match" if max(dense for dense, _ in scores) < 0.22 else "semantic"
        # Retain actual recipe evidence for future grounded explanations.
        from app.schemas.recommendations import CravingEvidence

        ranked = []
        for item, text, (dense, lexical) in zip(feasible, texts, scores, strict=True):
            score = dense
            ranked.append(
                item.model_copy(
                    update={
                        "craving": CravingEvidence(
                            score=score,
                            cosine=dense,
                            lexical=lexical,
                            representation_sha256=fingerprint(text),
                        )
                    }
                )
            )
        ranked.sort(key=lambda item: -item.craving.score)
        if verifier_enabled():
            ranked = _refine(ranked, query, rerank_documents or documents)
        return ranked, status
    except Exception:
        logger.warning("Semantic ranking unavailable; using Phase 1 ranking")
        return feasible, "unavailable"
