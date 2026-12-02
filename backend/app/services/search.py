"""Opt-in search adapter around the byte-frozen Phase 1 / Ordinary implementation."""

import hashlib
import json

from app.core.settings import get_settings
from app.repositories.recipes import catalog_distribution, list_recipe_candidates
from app.services import culinary_hybrid, source_aware
from app.services import recommendations as ordinary
from app.services.query_router import ordinary_query, serving_query_status
from app.services.source_evidence import source_text
from app.services.source_titles import source_title_ids


def recommend_from_candidates(candidates, constraints, *, categories=None):
    status = serving_query_status(constraints.craving)
    if constraints.search_mode == "ordinary":
        return _ordinary(candidates, constraints, categories, status)
    candidates = list(candidates)
    settings = get_settings()
    hybrid = settings.experimental_search_enabled and settings.culinary_hybrid_enabled
    ordinary_status = status
    bounded = len(candidates) <= culinary_hybrid.MAX_RECIPES
    title_ids = set()
    if bounded and status == "vague" and settings.experimental_search_enabled:
        title_ids = source_title_ids(constraints.craving, candidates)
    if hybrid and not title_ids and status == "vague":
        status = serving_query_status(constraints.craving, multilingual=True)
    applicable = status is None
    # Internally collect the ranking already computed in full by Ordinary, then
    # slice exactly once after refinement. The PUBLIC limit remains at most 100.
    all_constraints = (
        constraints.model_copy(update={"limit": max(1, len(candidates)), "offset": 0})
        if (applicable or title_ids) and bounded
        else constraints
    )
    fields = {"requested_search_mode": "experimental", "experimental_status": "not_applicable"}
    if hybrid and applicable and bounded and not title_ids:
        result = ordinary.recommend_from_candidates(
            candidates, all_constraints.model_copy(update={"craving": ""}), categories=categories
        )
        if not result.total_feasible:
            return result.model_copy(update={**fields, "craving_status": "no_candidates"})
        ranked, reason, answerability = culinary_hybrid.refine(
            constraints.craving, result.recommendations, candidates, settings
        )
        if reason:
            fallback = _ordinary(candidates, constraints, categories, ordinary_status)
            return fallback.model_copy(
                update={
                    **fields,
                    "experimental_status": "fallback",
                    "experimental_fallback_reason": reason,
                }
            )
        fields.update(
            applied_search_mode="experimental",
            experimental_status="applied",
            craving_status="semantic",
            craving_answerability=answerability,
        )
        return _page(result, ranked, constraints, fields)

    result = _ordinary(candidates, all_constraints, categories, ordinary_status)
    ranked = result.recommendations
    if title_ids and any(item.id in title_ids for item in ranked):
        ranked = sorted(ranked, key=lambda item: item.id not in title_ids)
        fields.update(
            applied_search_mode="experimental",
            experimental_status="applied",
            craving_status="source_title",
        )
    elif applicable and result.craving_status != "no_candidates":
        reason = "unavailable"
        if bounded and result.craving_status in {"semantic", "weak_match"}:
            eligible = {r.id for r in ranked}
            documents = {r.id: source_text(r) for r in candidates if r.id in eligible}
            ranked, reason = source_aware.refine(ranked, constraints.craving, documents)
        fields.update(
            applied_search_mode="experimental" if reason is None else "ordinary",
            experimental_status="applied" if reason is None else "fallback",
            experimental_fallback_reason=reason,
        )
    if (applicable or title_ids) and bounded:
        return _page(result, ranked, constraints, fields)
    return result.model_copy(update=fields)


def _ordinary(candidates, constraints, categories, status):
    if constraints.craving:
        craving = "" if status else ordinary_query(constraints.craving)
        constraints = constraints.model_copy(update={"craving": craving})
    result = ordinary.recommend_from_candidates(candidates, constraints, categories=categories)
    return result.model_copy(update={"craving_status": status}) if status else result


def _page(result, ranked, constraints, fields):
    if fields["experimental_status"] == "applied":
        fields["catalog_revision"] = hashlib.sha256(
            json.dumps(
                [r.model_dump(mode="json") for r in ranked],
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
    fields["recommendations"] = ranked[constraints.offset : constraints.offset + constraints.limit]
    return result.model_copy(update=fields)


def recommend_meals(session, constraints):
    return recommend_from_candidates(
        list_recipe_candidates(session, scope=constraints.recipe_scope, serving=True),
        constraints,
        # The complete active catalog is already loaded for all-scope searches.
        # Ordinary computes this same reviewed distribution while evaluating it.
        categories=(None if constraints.recipe_scope == "all" else catalog_distribution(session)),
    )
