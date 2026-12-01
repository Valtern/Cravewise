"""Pinned source-title lookup must stay inside the same Phase 1 result set."""

import unicodedata
from types import SimpleNamespace

from test_recommendations import meal, requirement

from app.models import ImportedRecipe
from app.schemas.constraints import MealSearchConstraints
from app.services import search, source_titles


def test_exact_native_lookup_preserves_filters_pages_and_rollback(monkeypatch):
    title = "백김치"
    source, revision = source_titles._titles()[title][0]
    preferred = meal([requirement("cabbage")], name="White kimchi", id=2)
    preferred.import_record = ImportedRecipe(
        source=source,
        content_hash=revision,
        source_url="https://example.org/recipe",
        data={"license": {}},
    )
    rows = [meal([requirement()], name="A meal"), preferred]
    settings = SimpleNamespace(experimental_search_enabled=True)
    monkeypatch.setattr(search, "get_settings", lambda: settings)

    def request(query=title, mode="experimental", **changes):
        return search.recommend_from_candidates(
            rows,
            MealSearchConstraints(
                budget=None, recipe_scope="all", search_mode=mode, craving=query, **changes
            ),
        )

    control = request(mode="ordinary")
    assert control.craving_status == "vague"
    assert [item.id for item in control.recommendations] == [1, 2]
    first = request(unicodedata.normalize("NFD", title), limit=1)
    second = request(limit=1, offset=1)
    assert first.craving_status == "source_title" and first.recommendations[0].id == 2
    assert second.recommendations[0].id == 1 and first.catalog_revision == second.catalog_revision
    assert first.total_feasible == 2 and second.total_feasible == 2
    blocked = request(excluded_ingredients=["cabbage"])
    assert blocked.experimental_status == "not_applicable"
    assert [item.id for item in blocked.recommendations] == [1]
    assert request(cook_now=True).total_feasible == 0
    for extended in (title + " 빼고", title[:-1], "不要" + title):
        assert request(extended).craving_status == "vague"
    assert request(title + " without salt").craving_status == "restriction_guidance"
    preferred.import_record.content_hash = "0" * 64
    assert request().craving_status == "vague"
    preferred.import_record.content_hash = revision
    settings.experimental_search_enabled = False
    assert request().recommendations == control.recommendations
