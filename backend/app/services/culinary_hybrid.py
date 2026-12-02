"""Local multilingual E5, BM25 and bounded culinary preferences over feasible recipes."""

import base64
import gzip
import hashlib
import io
import json
import logging
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from threading import Lock

import numpy as np

from app.core.config import BACKEND_DIR
from app.schemas.recommendations import CravingEvidence
from app.services.query_router import normalized, serving_query_status
from app.services.semantic import STOP, Encoder
from app.services.source_evidence import source_text

MODEL_ID = "Xenova/multilingual-e5-small"
MODEL_REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
MODEL_FILES = {
    "model_int8.onnx": (
        "onnx/model_int8.onnx",
        "4d24e2bc01a447951524466ef533e52944bf48509e6552810bcee1a2711cb02c",
    ),
    "tokenizer.json": (
        "tokenizer.json",
        "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    ),
}
INDEX_PATH = BACKEND_DIR / "app/data/culinary_hybrid_index.json.gz"
POLICY = "multilingual-e5-bm25-facets-v2"
MAX_PASSAGE_TOKENS = 512
MAX_RECIPES = 10000
MAX_COMPRESSED = 12 * 1024 * 1024
MAX_EXPANDED = 48 * 1024 * 1024
MAX_FACET_ADJUSTMENT = 0.06
FACET_TIERS = {"explicit", "culinary_inference"}
_SHA = re.compile(r"[0-9a-f]{64}")
_CJK = re.compile(r"([\u3040-\u30ff\u3400-\u9fff\uac00-\ud7a3]+)")
_CHOICE = re.compile(r"\b(?:or|either|o|u|ou|oder)\b|[/或]|または|もしくは|또는|혹은|아니면")
_NEGATIVE = re.compile(
    r"\b(?:not|no|without|avoid|less|never|except|instead of|rather than|sin|sans|ohne)\b|"
    r"\b\w+n['’]t\b|不要|不想|不是|不吃|別|别|以外|じゃなく|ではなく|の代わりに|말고|아닌"
)
_MILD = re.compile(r"\b(?:not too spicy|mild(?:ly spicy)?|sin mucho picante)\b|不要太辣")
_NO_OVEN = re.compile(
    r"\b(?:no[- ]bake|(?:no|without(?: using)?) (?:an? )?oven|sin horno|sans four)\b"
    r"|不要用烤箱"
)
_TERMS = {
    "serving_temp": {
        "hot": r"\b(?:piping hot|served hot|hot (?:soup|noodles|broth))\b|熱湯|热汤",
        "warm": r"\bwarm\b|溫熱|温热",
        "chilled": r"\b(?:chill(?:ed)?|ice[- ]cold|served cold|cold (?:noodles|soup|salad))\b"
        r"|涼麵|凉面",
    },
    "spice": {"hot": r"\b(?:very spicy|fiery|extra spicy)\b"},
    "textures": {
        "crisp": r"\b(?:crisp(?:y)?|crunch(?:y)?)\b|酥脆",
        "creamy": r"\bcreamy\b",
        "chewy": r"\bchewy\b",
    },
    "flavors": {
        "tangy": r"\b(?:tangy|tart|sour)\b",
        "smoky": r"\bsmok(?:y|ey|ed)\b",
        "savory": r"\b(?:savou?ry|umami)\b",
    },
}
_OVEN_METHOD = re.compile(r"\b(?:oven|bak(?:e|ed|ing)|roast(?:ed|ing)?)\b")
_DISH = re.compile(
    r"\b(?:ramen|pho|phở|pad thai|fried rice|pizza)\b|拉麵|拉面|ラーメン|라면|라멘|炒飯|炒饭"
)
_DISH_EQUIVALENTS = {
    "phở": "pho",
    "拉麵": "ramen",
    "拉面": "ramen",
    "ラーメン": "ramen",
    "라면": "ramen",
    "라멘": "ramen",
    "炒飯": "fried rice",
    "炒饭": "fried rice",
}
_DISH_NAMES = {"ramen", "pho", "pad thai", "fried rice", "pizza"}
_FACET_ENUMS = {
    "serving_temp": {"hot", "warm", "room", "chilled"},
    "spice": {"mild", "medium", "hot"},
}
_COMPONENT_ROLES = {
    "binder",
    "coating",
    "served_sauce",
    "dipping_sauce",
    "broth",
    "filling",
    "topping",
    "garnish",
    "marinade",
    "dressing",
    "side",
}
logger = logging.getLogger(__name__)
_load_lock = Lock()


class HybridEncoder(Encoder):
    def __init__(self, directory, *, max_tokens=192):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for name, (_, expected) in MODEL_FILES.items():
            with (directory / name).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError("Hybrid model checksum mismatch")
        self.np = np
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=max_tokens)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(directory / "model_int8.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self.lock = Lock()


def lexical_terms(text):
    parts = _CJK.split(normalized(text))
    terms = []
    for part in parts[::2]:
        terms.extend(word for word in re.findall(r"[^\W_]+", part) if word not in STOP)
    for part in parts[1::2]:
        terms.extend([part] if len(part) == 1 else (part[i : i + 2] for i in range(len(part) - 1)))
    return Counter(terms)


def recipe_key(recipe):
    record = recipe.import_record
    return f"{record.source}:{record.external_id}" if record else f":local:{recipe.id}"


def recipe_fingerprint(recipe):
    record = recipe.import_record
    metadata = (record.operational_data.get("semantic_metadata") or {}) if record else {}
    payload = [
        record.content_hash if record else None,
        metadata.get("native_title"),
        recipe.cuisine,
        recipe.servings,
        recipe.prep_minutes,
        source_text(recipe),
    ]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode()).hexdigest()


def facet_preferences(query):
    text = normalized(query)
    if _CHOICE.search(text):
        return {}
    hints = {}
    mild, no_oven = _MILD.search(text), _NO_OVEN.search(text)
    text = _NO_OVEN.sub(" ", _MILD.sub(" ", text))
    if _NEGATIVE.search(text):
        return {}
    if mild:
        hints["spice"] = "mild"
    if no_oven:
        hints["cooking_methods"] = "no_oven"
    if re.search(r"\b(?:cream|creamy) sauce\b", text):
        hints["component_roles"] = "creamy_sauce"
        text = re.sub(r"\b(?:cream|creamy) sauce\b", " ", text)
    for key, patterns in _TERMS.items():
        matches = [value for value, pattern in patterns.items() if re.search(pattern, text)]
        if len(matches) == 1 and key not in hints:
            hints[key] = matches[0]
    return hints


def facet_adjustment(hints, facets):
    total = 0.0
    for key, target in hints.items():
        if key not in facets:
            continue
        value, tier = facets[key]
        weight = 0.03 if tier == "explicit" else 0.015
        if key == "serving_temp":
            if value == target:
                total += weight
            elif "chilled" in (target, value):
                total -= weight
        elif key == "spice":
            if value == target:
                total += weight
            elif value in {"hot", "mild"}:
                total -= weight
        elif key == "cooking_methods":
            if any(_OVEN_METHOD.search(method) for method in value):
                total -= weight
        elif key == "component_roles":
            if any(
                role == "served_sauce" and re.search(r"\bcream(?:y)?\b", name)
                for name, role in value
            ):
                total += weight
        elif any(re.fullmatch(_TERMS[key][target], label) for label in value):
            total += weight
    return max(-MAX_FACET_ADJUSTMENT, min(MAX_FACET_ADJUSTMENT, total))


def dish_terms(text):
    text = _NO_OVEN.sub(" ", _MILD.sub(" ", normalized(text)))
    if _CHOICE.search(text) or _NEGATIVE.search(text):
        return set()
    return {_DISH_EQUIVALENTS.get(term, term) for term in _DISH.findall(text)}


def _local_path(value):
    if re.match(r"^(?:[a-z][a-z\d+.-]+:|[/\\]{2})", str(value), re.I):
        raise ValueError("Hybrid files must use local paths")
    return Path(value)


def _is_sha(value):
    return isinstance(value, str) and _SHA.fullmatch(value) is not None


def _valid_facet(key, evidence):
    if not isinstance(evidence, list) or len(evidence) != 2:
        return False
    value, tier = evidence
    if not isinstance(tier, str) or tier not in FACET_TIERS:
        return False
    if key in _FACET_ENUMS:
        return isinstance(value, str) and value in _FACET_ENUMS[key]
    if not isinstance(value, list) or not 1 <= len(value) <= 4:
        return False
    if key == "component_roles":
        return all(
            isinstance(item, list)
            and len(item) == 2
            and isinstance(item[0], str)
            and 0 < len(item[0]) <= 96
            and isinstance(item[1], str)
            and item[1] in _COMPONENT_ROLES
            for item in value
        )
    return key in {"cooking_methods", "textures", "flavors"} and all(
        isinstance(item, str) and 0 < len(item) <= 96 for item in value
    )


def read_index(path, checksum):
    if not _is_sha(checksum):
        raise ValueError("Hybrid index requires a pinned checksum")
    with _local_path(path).open("rb") as source:
        raw = source.read(MAX_COMPRESSED + 1)
    if len(raw) > MAX_COMPRESSED or hashlib.sha256(raw).hexdigest() != checksum:
        raise ValueError("Hybrid index checksum mismatch")
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        expanded = stream.read(MAX_EXPANDED + 1)
    if len(expanded) > MAX_EXPANDED:
        raise ValueError("Hybrid index exceeds size limit")
    data = json.loads(expanded)
    if (
        not isinstance(data, dict)
        or data.get("policy") != POLICY
        or data.get("model_revision") != MODEL_REVISION
        or not all(_is_sha(data.get(key)) for key in ("snapshot_sha256", "cards_sha256"))
    ):
        raise ValueError("Incompatible hybrid index")
    records = data.get("records")
    if not isinstance(records, dict) or not 0 < len(records) <= MAX_RECIPES:
        raise ValueError("Invalid hybrid records")
    encoded = data.get("vectors")
    if not isinstance(encoded, str):
        raise ValueError("Invalid hybrid vectors")
    vectors = np.frombuffer(base64.b64decode(encoded, validate=True), dtype="<f4")
    vectors = vectors.reshape(len(records), 384)
    if not np.isfinite(vectors).all() or not np.allclose(
        np.linalg.norm(vectors, axis=1), 1.0, atol=1e-4
    ):
        raise ValueError("Invalid hybrid vectors")
    indices = set()
    for key, record in records.items():
        if not key or not isinstance(record, dict):
            raise ValueError("Invalid hybrid record")
        index = record.get("index")
        if type(index) is not int or not 0 <= index < len(records) or index in indices:
            raise ValueError("Invalid hybrid record index")
        indices.add(index)
        for field in ("fingerprint", "representation_sha256"):
            if not _is_sha(record.get(field)):
                raise ValueError("Invalid hybrid fingerprint")
        facets, terms = record.get("facets"), record.get("dish_terms")
        if not isinstance(facets, dict) or not all(_valid_facet(k, v) for k, v in facets.items()):
            raise ValueError("Invalid hybrid facets")
        if not isinstance(terms, list) or not all(
            isinstance(term, str) and term in _DISH_NAMES for term in terms
        ):
            raise ValueError("Invalid hybrid dish terms")
    postings = data.get("postings")
    if not isinstance(postings, dict):
        raise ValueError("Invalid BM25 postings")
    for term, rows in postings.items():
        if not term or not isinstance(rows, list) or not rows:
            raise ValueError("Invalid BM25 posting list")
        last = -1
        for row in rows:
            if not isinstance(row, list) or len(row) != 2:
                raise ValueError("Invalid BM25 posting")
            index, weight = row
            if (
                type(index) is not int
                or not last < index < len(records)
                or type(weight) not in (int, float)
                or not 0 < weight < 100
            ):
                raise ValueError("Invalid BM25 posting")
            last = index
    return records, vectors, postings


class BusyError(RuntimeError):
    pass


class StaleIndexError(ValueError):
    pass


class HybridEngine:
    def __init__(self, model_dir, index_path, index_sha256):
        model_dir = _local_path(model_dir)
        self.records, self.vectors, self.postings = read_index(index_path, index_sha256)
        self.encoder = HybridEncoder(model_dir)
        self.lock = Lock()

    def rank(self, query, eligible_recipes):
        if len(query) > 300 or serving_query_status(query, multilingual=True):
            raise ValueError("Query is not routable to hybrid ranking")
        if not eligible_recipes:
            return [], {}, None
        records = [self.records.get(recipe_key(recipe)) for recipe in eligible_recipes]
        if any(
            record is None or record["fingerprint"] != recipe_fingerprint(recipe)
            for record, recipe in zip(records, eligible_recipes, strict=True)
        ):
            raise StaleIndexError("Feasible recipe is missing or stale")
        if not self.lock.acquire(blocking=False):
            raise BusyError("Hybrid CPU encoder already in use")
        try:
            query_vector = self.encoder.encode([f"query: {query}"])[0]
        finally:
            self.lock.release()
        if not np.isfinite(query_vector).all() or not np.isclose(np.linalg.norm(query_vector), 1):
            raise ValueError("Invalid hybrid query vector")

        indices = [record["index"] for record in records]
        cosine = np.einsum("ij,j->i", self.vectors[indices], query_vector)
        bm25 = np.zeros(len(self.records))
        for term in lexical_terms(query):
            for index, weight in self.postings.get(term, ()):
                bm25[index] += weight
        bm25 = bm25[indices] / (bm25[indices] + 3.0)
        hints = facet_preferences(query)
        priorities = {}
        for recipe, record, dense, lexical in zip(
            eligible_recipes, records, cosine, bm25, strict=True
        ):
            score = 0.85 * dense + 0.15 * lexical + facet_adjustment(hints, record["facets"])
            priorities[recipe.id] = CravingEvidence(
                model="multilingual-e5-small-int8",
                policy=POLICY,
                score=round(float(score), 6),
                cosine=round(float(dense), 6),
                lexical=round(float(lexical), 6),
                representation_sha256=record["representation_sha256"],
            )
        order = sorted(priorities, key=lambda rid: -priorities[rid].score)
        answerability = None
        wanted = dish_terms(query)
        # Only a single expressed dish identity is checked. Missing soft traits are unknown.
        if len(wanted) == 1 and not any(
            wanted.intersection(record["dish_terms"]) for record in records
        ):
            answerability = "no_confirmed_match"
        return order, priorities, answerability


@lru_cache(maxsize=1)
def _load_engine(model_dir, index_path, checksum):
    try:
        return HybridEngine(model_dir, index_path, checksum)
    except Exception:
        logger.warning("Culinary hybrid unavailable; using Ordinary ranking")
        return None


def refine(query, feasible, recipes, settings):
    by_id = {item.id: item for item in feasible}
    authorized = {recipe.id: recipe for recipe in recipes if recipe.id in by_id}
    if not _load_lock.acquire(blocking=False):
        return feasible, "loading", None
    try:
        engine = _load_engine(
            settings.culinary_hybrid_model_dir,
            settings.culinary_hybrid_index_path,
            settings.culinary_hybrid_index_sha256,
        )
    finally:
        _load_lock.release()
    if engine is None:
        return feasible, "unavailable", None
    try:
        order, priorities, answerability = engine.rank(query, [authorized[rid] for rid in by_id])
        if (
            len(order) != len(by_id)
            or set(order) != by_id.keys()
            or priorities.keys() != by_id.keys()
            or any(not math.isfinite(value.score) for value in priorities.values())
            or answerability not in (None, "no_confirmed_match")
        ):
            raise ValueError("Invalid hybrid ranking output")
        ranked = [by_id[rid].model_copy(update={"craving": priorities[rid]}) for rid in order]
        return ranked, None, answerability
    except BusyError:
        return feasible, "busy", None
    except StaleIndexError:
        return feasible, "unavailable", None
    except Exception:
        logger.warning("Culinary hybrid query failed; using Ordinary ranking")
        return feasible, "unavailable", None
