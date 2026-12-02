"""Opt-in ranking over recipes admitted by the Phase 1 evaluator."""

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
    fields = {"requested_search_mode": "experimental", "experimental_status": "not_applicable"}
    if not bounded or not (applicable or title_ids):
        result = _ordinary(candidates, constraints, categories, ordinary_status)
        if applicable and result.craving_status != "no_candidates":
            fields.update(
                experimental_status="fallback", experimental_fallback_reason="unavailable"
            )
        return result.model_copy(update=fields)

    def rank_ordinary(feasible):
        craving = "" if ordinary_status else ordinary_query(constraints.craving)
        ranked, status = ordinary.rank_craving(feasible, candidates, craving)
        return ranked, ordinary_status or status

    def rank(feasible):
        if hybrid and not title_ids:
            if not feasible:
                return feasible, "no_candidates"
            ranked, reason, answerability = culinary_hybrid.refine(
                constraints.craving, feasible, candidates, settings
            )
            if reason:
                fields.update(experimental_status="fallback", experimental_fallback_reason=reason)
                return rank_ordinary(feasible)
            fields.update(
                applied_search_mode="experimental",
                experimental_status="applied",
                craving_answerability=answerability,
            )
            return ranked, "semantic"

        ranked, status = rank_ordinary(feasible)
        if title_ids and any(item.id in title_ids for item in ranked):
            fields.update(applied_search_mode="experimental", experimental_status="applied")
            return sorted(ranked, key=lambda item: item.id not in title_ids), "source_title"
        if applicable and status != "no_candidates":
            reason = "unavailable"
            if status in {"semantic", "weak_match"}:
                eligible = {r.id for r in ranked}
                documents = {r.id: source_text(r) for r in candidates if r.id in eligible}
                ranked, reason = source_aware.refine(ranked, constraints.craving, documents)
            fields.update(
                applied_search_mode="experimental" if reason is None else "ordinary",
                experimental_status="applied" if reason is None else "fallback",
                experimental_fallback_reason=reason,
            )
        return ranked, status

    # Phase 1 evaluates once, then fingerprints and pages the final order.
    result = ordinary.recommend_from_candidates(
        candidates, constraints, categories=categories, ranker=rank
    )
    return result.model_copy(update=fields)


def _ordinary(candidates, constraints, categories, status):
    if constraints.craving:
        craving = "" if status else ordinary_query(constraints.craving)
        constraints = constraints.model_copy(update={"craving": craving})
    result = ordinary.recommend_from_candidates(candidates, constraints, categories=categories)
    return result.model_copy(update={"craving_status": status}) if status else result


def recommend_meals(session, constraints):
    return recommend_from_candidates(
        list_recipe_candidates(session, scope=constraints.recipe_scope, serving=True),
        constraints,
        # The complete active catalog is already loaded for all-scope searches.
        # Ordinary computes this same reviewed distribution while evaluating it.
        categories=(None if constraints.recipe_scope == "all" else catalog_distribution(session)),
    )
