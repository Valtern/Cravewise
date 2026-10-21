"""Live study inference adapter. Public frozen data; unchanged application policies."""

import hashlib
import json
import platform
import time
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from app.schemas.constraints import MealSearchConstraints
from app.services import semantic
from app.services.craving_pipeline import POLICY
from app.services.craving_reranker import recipe_evidence
from app.services.recommendations import recommend_from_candidates
from research.phase1.snapshot import candidates, load

BACKEND = Path(__file__).resolve().parents[2]
CATALOG = BACKEND / "research/asian_catalog/catalog_expanded.json.gz"
POLICY_SOURCES = [
    "app/services/recommendations.py",
    "app/services/semantic.py",
    "app/services/craving_pipeline.py",
    "app/services/craving_plan.py",
    "app/services/craving_reranker.py",
    "app/services/craving_verifier.py",
    "research/human_study/engine.py",
]


@lru_cache
def catalog():
    snapshot, sha = load(CATALOG)
    recipes = candidates(snapshot)
    return snapshot, sha, recipes, {r.id: r for r in recipes}


def metadata():
    snapshot, sha, recipes, _ = catalog()
    return {
        "catalog_sha256": sha,
        "catalog_captured_at": snapshot["captured_at"],
        "catalog_recipes": len(recipes),
        "price_context": (
            "Frozen reference prices; estimated additional TWD spend, not a store quote"
        ),
        "minilm_model": semantic.MODEL_ID,
        "minilm_revision": semantic.MODEL_REVISION,
        "representation": semantic.REPRESENTATION,
        "gpu_policy": POLICY,
        "source_hashes": {
            name: hashlib.sha256((BACKEND / name).read_text(encoding="utf-8").encode()).hexdigest()
            for name in POLICY_SOURCES
        },
        "python": platform.python_version(),
    }


def ingredient_options():
    snapshot, _, _, _ = catalog()
    return sorted({r["ingredient"]["normalized_name"] for r in snapshot["ingredients"]})


def prepare_search(request):
    started = time.perf_counter()
    constraints = MealSearchConstraints.model_validate(request)
    if semantic.verifier_enabled():
        raise RuntimeError("The study CPU baseline must keep the optional verifier disabled")
    _, _, recipes, by_id = catalog()
    # Trusted internal pagination only: the validated public constraints and every
    # feasibility/ranking rule remain intact. The study must preserve the full list.
    complete = constraints.model_copy(update={"offset": 0, "limit": len(recipes)})
    response = recommend_from_candidates(recipes, complete)
    if response.craving_status == "unavailable":
        raise RuntimeError("MiniLM inference is unavailable; cannot create a paired comparison")
    order = [r.id for r in response.recommendations]
    if len(order) != response.total_feasible or len(set(order)) != len(order):
        raise ValueError("Incomplete authoritative Phase 1 result")
    documents = []
    for result in response.recommendations:
        recipe = by_id[result.id]
        document = result.model_dump(mode="json")
        document["all_ingredients"] = [
            {
                "name": line.ingredient.normalized_name,
                "quantity": str(line.quantity) if line.quantity is not None else None,
                "unit": line.unit,
                "source_measure": line.source_measure,
                "optional": line.is_optional,
            }
            for line in recipe.ingredients
        ]
        documents.append(document)
    applied = bool(order) and response.craving_status in {"semantic", "weak_match"}
    gpu_input = (
        {
            "query": constraints.craving,
            "order": order,
            "evidence": {str(rid): recipe_evidence(by_id[rid]) for rid in order},
            "names": {str(rid): by_id[rid].name for rid in order},
        }
        if applied
        else None
    )
    return {
        "status": response.craving_status,
        "constraints": constraints.model_dump(mode="json"),
        "baseline_order": order,
        "recipes": documents,
        "gpu_input": gpu_input,
        "discovery": response.discovery.model_dump(mode="json"),
        "metadata": {
            **metadata(),
            "evaluated_at": datetime.now(UTC).isoformat(),
            "baseline_policy": "cosine-phase1-ties-v1",
            "baseline_ms": round(1000 * (time.perf_counter() - started), 3),
            "gpu_applied": applied,
            "baseline_result_revision": response.catalog_revision,
            "gpu_input_sha256": hashlib.sha256(
                json.dumps(gpu_input, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest(),
        },
    }


def complete_pair(prepared, gpu):
    if prepared["gpu_input"] is None:
        return {
            **prepared,
            "gpu_order": prepared["baseline_order"],
            "gpu_metadata": {"applied": False},
        }
    order = gpu.get("order", [])
    expected = prepared["baseline_order"]
    if len(order) != len(expected) or set(order) != set(expected):
        raise ValueError("GPU changed feasible membership")
    meta = gpu.get("metadata", {})
    if not meta.get("device"):
        raise ValueError("Missing live GPU device provenance")
    if meta.get("policy") != POLICY or meta.get("live_inference") is not True:
        raise ValueError("Missing live policy provenance")
    return {**prepared, "gpu_order": order, "gpu_metadata": meta}
