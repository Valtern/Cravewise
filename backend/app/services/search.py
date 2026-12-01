"""Opt-in search adapter around the byte-frozen Phase 1 / Ordinary implementation."""

import hashlib
import json

from app.core.settings import get_settings
from app.repositories.recipes import catalog_distribution, list_recipe_candidates
from app.services import recommendations as ordinary
from app.services import source_aware
from app.services.semantic import query_status
from app.services.source_evidence import source_text
from app.services.source_titles import source_title_ids


def recommend_from_candidates(candidates, constraints, *, categories=None):
    if constraints.search_mode == "ordinary":
        return ordinary.recommend_from_candidates(candidates, constraints, categories=categories)
    candidates = list(candidates)
    status = query_status(constraints.craving)
    applicable = not status
    bounded = len(candidates) <= 10000
    title_ids = set()
    if bounded and status == "vague" and get_settings().experimental_search_enabled:
        title_ids = source_title_ids(constraints.craving, candidates)
    # Internally collect the ranking already computed in full by Ordinary, then
    # slice exactly once after refinement. The PUBLIC limit remains at most 100.
    all_constraints = (
        constraints.model_copy(update={"limit": max(1, len(candidates)), "offset": 0})
        if (applicable or title_ids) and bounded
        else constraints
    )
    result = ordinary.recommend_from_candidates(candidates, all_constraints, categories=categories)
    fields = {"requested_search_mode": "experimental", "experimental_status": "not_applicable"}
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
    if fields.get("experimental_status") == "applied":
        fields["catalog_revision"] = hashlib.sha256(
            json.dumps(
                [r.model_dump(mode="json") for r in ranked],
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
    if (applicable or title_ids) and bounded:
        fields["recommendations"] = ranked[
            constraints.offset : constraints.offset + constraints.limit
        ]
    return result.model_copy(update=fields)


def recommend_meals(session, constraints):
    return recommend_from_candidates(
        list_recipe_candidates(session, scope=constraints.recipe_scope, serving=True),
        constraints,
        # The complete active catalog is already loaded for all-scope searches.
        # Ordinary computes this same reviewed distribution while evaluating it.
        categories=(None if constraints.recipe_scope == "all" else catalog_distribution(session)),
    )
