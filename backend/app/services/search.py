"""Opt-in search adapter around the byte-frozen Phase 1 / Ordinary implementation."""

import hashlib
import json

from app.repositories.recipes import catalog_distribution, list_recipe_candidates
from app.services import recommendations as ordinary
from app.services import source_aware
from app.services.semantic import query_status
from app.services.source_evidence import source_text


def recommend_from_candidates(candidates, constraints, *, categories=None):
    if constraints.search_mode == "ordinary":
        return ordinary.recommend_from_candidates(candidates, constraints, categories=categories)
    candidates = list(candidates)
    applicable = not query_status(constraints.craving)
    bounded = len(candidates) <= 10000
    # Internally collect the ranking already computed in full by Ordinary, then
    # slice exactly once after refinement. The PUBLIC limit remains at most 100.
    all_constraints = (
        constraints.model_copy(update={"limit": max(1, len(candidates)), "offset": 0})
        if applicable and bounded
        else constraints
    )
    result = ordinary.recommend_from_candidates(candidates, all_constraints, categories=categories)
    fields = {"requested_search_mode": "experimental", "experimental_status": "not_applicable"}
    ranked = result.recommendations
    if applicable and result.craving_status != "no_candidates":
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
        if reason is None:
            fields["catalog_revision"] = hashlib.sha256(
                json.dumps(
                    [r.model_dump(mode="json") for r in ranked],
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode()
            ).hexdigest()
    if applicable and bounded:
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
