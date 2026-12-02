"""Acquire the pinned encoder at build time and prepare its offline catalog index."""

import argparse
import base64
import json
import math
import shutil
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from app.services.culinary_hybrid import (
    FACET_TIERS,
    INDEX_PATH,
    MAX_PASSAGE_TOKENS,
    MAX_RECIPES,
    MODEL_FILES,
    MODEL_ID,
    MODEL_REVISION,
    POLICY,
    HybridEncoder,
    dish_terms,
    lexical_terms,
    read_index,
    recipe_fingerprint,
    recipe_key,
)
from app.services.query_router import normalized

_SCORED_FACETS = {
    "cooking_methods",
    "serving_temp",
    "spice",
    "textures",
    "flavors",
    "component_roles",
}


def download(directory):
    from hashlib import file_digest

    def verified(path, expected):
        if not path.is_file():
            return False
        with path.open("rb") as stream:
            return file_digest(stream, "sha256").hexdigest() == expected

    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as temp:
        for name, (remote, expected) in MODEL_FILES.items():
            target = directory / name
            if verified(target, expected):
                continue
            staged = Path(temp) / name
            url = f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/{remote}"
            with urllib.request.urlopen(url + "?download=true", timeout=120) as source:
                with staged.open("wb") as stream:
                    shutil.copyfileobj(source, stream)
            if not verified(staged, expected):
                raise ValueError("Downloaded hybrid model checksum mismatch")
            staged.replace(target)


def build(snapshot_path, cards_path, model_dir, output):
    # Research hydration and the compiler's input projection stay offline.
    from research.culinary_cards import compiler
    from research.phase1.snapshot import candidates, load

    snapshot, snapshot_hash = load(snapshot_path)
    sources = compiler.catalog_sources(snapshot)
    recipes = candidates(snapshot)
    bundle = compiler.read_json(cards_path)
    cards = bundle["cards"]
    if bundle["schema_version"] != compiler.SCHEMA_VERSION or not (
        0 < len(cards) == len(recipes) <= MAX_RECIPES
    ):
        raise ValueError("Expected one validated culinary card per snapshot recipe")

    records, passages, documents = {}, [], []
    for index, (recipe, source, card) in enumerate(zip(recipes, sources, cards, strict=True)):
        if (
            card["recipe_id"] != recipe.id
            or card["source_key"] != source["source_key"]
            or card["source_sha256"] != compiler.digest(source)
        ):
            raise ValueError(f"Culinary card has stale source evidence for recipe {recipe.id}")
        abstract = compiler.label(card["abstract"], 850)
        aliases = card["aliases"]
        if not isinstance(aliases, list) or len(aliases) > 4:
            raise ValueError(f"Invalid culinary aliases for recipe {recipe.id}")
        names = [recipe.name, *(compiler.label(alias, 180) for alias in aliases)]
        passage = f"passage: {'. '.join(names)}. {abstract}"
        ingredient_names = [line.ingredient.normalized_name for line in recipe.ingredients]
        passages.append(passage)
        documents.append(lexical_terms(f"{passage[9:]} {' '.join(ingredient_names)}"))

        facets = {}
        for key, evidence in card["facets"].items():
            tier, value = evidence["evidence_tier"], evidence["value"]
            if tier == "unknown" and value is None:
                continue
            if tier not in FACET_TIERS:
                raise ValueError(f"Invalid culinary evidence tier for recipe {recipe.id}")
            if key in _SCORED_FACETS:
                if key == "component_roles":
                    value = [[item["component"], item["role"]] for item in value]
                    valid = compiler.facet_value(key, value)
                    value = [[normalized(item["component"]), item["role"]] for item in valid]
                else:
                    value = compiler.facet_value(key, value)
                    if isinstance(value, list):
                        value = [normalized(item) for item in value]
                facets[key] = [value, tier]
        identities = dish_terms(recipe.name) | dish_terms(source.get("native_title") or "")
        records[recipe_key(recipe)] = {
            "index": index,
            "fingerprint": recipe_fingerprint(recipe),
            "representation_sha256": compiler.digest(card),
            "facets": facets,
            "dish_terms": sorted(identities),
        }

    postings = bm25_postings(documents)
    encoder = HybridEncoder(model_dir, max_tokens=MAX_PASSAGE_TOKENS)
    encoder.tokenizer.no_truncation()
    if any(len(encoder.tokenizer.encode(p).ids) > MAX_PASSAGE_TOKENS for p in passages):
        raise ValueError("Compiled passage exceeds the encoder context")
    vectors = np.concatenate(
        [encoder.encode(passages[start : start + 8]) for start in range(0, len(passages), 8)]
    ).astype("<f4")
    count = len(recipes)
    summed = vectors.sum(axis=0, dtype=np.float64)
    mean_cosine = (summed @ summed - count) / max(1, count * (count - 1))
    artifact = {
        "policy": POLICY,
        "model_revision": MODEL_REVISION,
        "snapshot_sha256": snapshot_hash,
        "cards_sha256": compiler.sha256(cards_path),
        "records": records,
        "postings": postings,
        "vectors": base64.b64encode(vectors.tobytes()).decode("ascii"),
    }
    with TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / "index.json.gz"
        compiler.write_atomic(staged, artifact)
        digest = compiler.sha256(staged)
        read_index(staged, digest)
        staged.replace(output)
    print(
        json.dumps(
            {
                "recipes": count,
                "bm25_terms": len(postings),
                "index_bytes": output.stat().st_size,
                "index_sha256": digest,
                "snapshot_sha256": snapshot_hash,
                "cards_sha256": artifact["cards_sha256"],
                "mean_pairwise_cosine": round(float(mean_cosine), 6),
            }
        ),
        flush=True,
    )


def bm25_postings(documents):
    frequency = Counter(term for document in documents for term in document)
    lengths = [document.total() for document in documents]
    average = max(1, sum(lengths) / len(lengths))
    count = len(documents)
    idf = {
        term: math.log1p((count - hits + 0.5) / (hits + 0.5)) for term, hits in frequency.items()
    }
    postings = defaultdict(list)
    for index, (document, length) in enumerate(zip(documents, lengths, strict=True)):
        denominator = 1.2 * (0.25 + 0.75 * length / average)
        for term, term_frequency in document.items():
            weight = idf[term] * 2.2 * term_frequency / (term_frequency + denominator)
            postings[term].append([index, round(weight, 6)])
    return dict(postings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--cards", type=Path)
    parser.add_argument("--output", type=Path, default=INDEX_PATH)
    parser.add_argument("--check-index", metavar="SHA256")
    args = parser.parse_args()
    if bool(args.snapshot) != bool(args.cards):
        parser.error("--snapshot and --cards must be supplied together")
    if args.check_index:
        read_index(args.output, args.check_index)
    if args.download:
        download(args.model_dir)
    if args.snapshot:
        build(args.snapshot, args.cards, args.model_dir, args.output)
