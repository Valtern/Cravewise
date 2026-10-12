"""Pinned local examples exercise source boundaries without network acquisition."""

import json

from research.catalog_expansion.extract_sources import continued_pages, usda_posts


def test_pdf_continuation_heading_can_follow_ingredients_and_method():
    pages = [
        "Thai curry\n1 Heat oil.\n2 Add vegetables.\ncontinued on page 42",
        "3 Add coconut milk.\n4 Simmer until tender.\nThai curry (continued)\n"
        "deliciously healthy dinners",
        "Different curry (continued)\n5 Do not include this other recipe.",
    ]
    result = continued_pages(pages, 0, "Thai curry")
    assert result == (
        "Thai curry\n1 Heat oil.\n2 Add vegetables.\n3 Add coconut milk.\n4 Simmer until tender."
    )


def test_usda_serving_tabs_do_not_duplicate_ingredients(tmp_path):
    ingredient = (
        '<div class="wprm-recipe-ingredients-container">'
        '<div class="wprm-recipe-group-name">6 servings</div>'
        '<div class="wprm-recipe-ingredient">'
        '<span class="wprm-recipe-ingredient-amount">½</span> '
        '<span class="wprm-recipe-ingredient-unit">cup</span> '
        '<span class="wprm-recipe-ingredient-name">brown rice, cooked</span>'
        "</div></div>"
    )
    post = {
        "id": 42,
        "modified_gmt": "2026-10-12T00:00:00",
        "link": "https://example.org/recipe",
        "title": {"rendered": "Rice bowl"},
        "categories": [2645],
        "content": {
            "rendered": "<article>"
            + ingredient * 3
            + '<div class="wprm-recipe-instruction-text">Heat rice until steaming.</div>'
            + "</article>"
        },
    }
    (tmp_path / "icn-home-posts-1.json").write_text(json.dumps([post]), encoding="utf-8")
    (recipe,) = usda_posts(tmp_path)
    assert len(recipe["ingredients"]) == 1
    assert recipe["ingredients"][0]["amount"] == "½"
    assert recipe["ingredients"][0]["name"] == "brown rice, cooked"
    assert recipe["steps"] == ["Heat rice until steaming."]
    assert recipe["serving_group"] == ["6 servings"]
