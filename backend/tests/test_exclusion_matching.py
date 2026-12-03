from functools import cache
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_recommendations import meal, requirement

from app.schemas.constraints import MealSearchConstraints
from app.services import incomplete_costs, recommendations, search
from research.phase1.snapshot import candidates, load

SNAPSHOT = (
    Path(__file__).resolve().parents[1]
    / "research/everyday_sources/ordinary-release-catalog.json.gz"
)


@cache
def source_recipes():
    snapshot, _ = load(SNAPSHOT)
    keys = {case[0] for case in SOURCE_CASES + OTHER_SEASONINGS}
    recipes = [
        row
        for row in snapshot["recipes"]
        if (row["import"]["source"], row["import"]["external_id"]) in keys
    ]
    return {
        (row.import_record.source, row.import_record.external_id): row
        for row in candidates({**snapshot, "recipes": recipes})
    }


SOURCE_CASES = [
    (("wikibooks", "210770"), "canned tomato sauce", ("tomato sauce",)),
    (("wikibooks", "210770"), "pecorino romano", (" Romano  Cheese ", "pecorino romano cheese")),
    (("wikibooks", "446699"), "firm tofu", ("tofu",)),
    (("wikibooks", "24098"), "soft tofu", ("tofu",)),
    (("wikibooks", "456521"), "medium-firm tofu", ("tofu",)),
    (("wikibooks", "456521"), "white miso", ("miso paste",)),
    (("wikibooks", "200471"), "pork chop seasoning blend", ("chop rub",)),
    (("wikibooks", "207337"), "poultry seasoning blend", ("poultry shake",)),
    (("wikibooks", "10428"), "sesame paste", ("tahini",)),
    (("wikibooks", "30691"), "dried penne", ("penne",)),
    (("wikibooks", "252224"), "reduced-sodium soy sauce", ("soy sauce",)),
    (
        ("wikibooks", "128587"),
        "chicken meat (cut unspecified)",
        ("chicken meat", "boneless skinless chicken"),
    ),
    (("wikibooks", "47816"), "bone-in chicken pieces", ("chicken pieces", "chicken parts")),
    (("wikibooks", "224962"), "grated coconut", ("coconut",)),
    (("wikibooks", "48584"), "fresh coconut flesh", ("coconut", "grated coconut")),
    (("wikibooks", "173704"), "pepper (color unspecified)", ("pepper", "black pepper")),
    (("wikibooks", "451064"), "black pepper", ("pepper", "pepper (color unspecified)")),
    (("wikibooks", "444569"), "cheese (type unspecified)", ("cheese",)),
    (("wikibooks", "23143"), "mushroom (species unspecified)", ("mushroom", "mushrooms")),
    (("wikibooks", "132729"), "canned mushroom pieces", ("mushrooms",)),
    (("basedcooking", "easy-chicken-and-rice-casserole"), "canned mushroom", ("mushrooms",)),
    (("wikibooks", "24098"), "dashi (composition unspecified)", ("dashi",)),
    (("wikibooks", "404301"), "rice wine (type unspecified)", ("rice wine",)),
    (
        ("wikibooks", "8329"),
        "ground-beef substitute (composition unspecified)",
        ("ground-beef substitute",),
    ),
    (("wikibooks", "198691"), "char siu (composition unspecified)", ("char siu",)),
    (("basedcooking", "menemen"), "green pepper (variety unspecified)", ("green peppers",)),
    (("wikibooks", "476297"), "fruit chutney (composition unspecified)", ("fruit chutney",)),
    (("wikibooks", "37229"), "deli turkey (composition unspecified)", ("deli turkey",)),
    (("wikibooks", "37229"), "salad dressing (composition unspecified)", ("salad dressing",)),
    (("basedcooking", "frijol-con-puerco"), "tortilla (grain unspecified)", ("tortillas",)),
    (
        ("basedcooking", "frijol-con-puerco"),
        "chiltomate (composition unspecified)",
        ("chiltomate",),
    ),
    (("wikibooks", "127011"), "dried pasta (shape unspecified)", ("dried pasta",)),
    (("wikibooks", "32960"), "whole fish (species unspecified)", ("whole fish",)),
    (
        ("wikibooks", "207337"),
        "white wheat flour (strength unspecified)",
        ("flour", "white wheat flour"),
    ),
    (
        ("howtocook", "howtocook-1a65efb5c3b641c0"),
        "dried glass noodles (starch unspecified)",
        ("glass noodles", "dried glass noodles"),
    ),
    (
        ("howtocook", "howtocook-0250e6ee464f70c8"),
        "culinary starch (botanical source unspecified)",
        ("starch", "culinary starch"),
    ),
    (
        ("howtocook", "howtocook-afde2c6a34186f7e"),
        "stock seasoning (composition unspecified)",
        ("chicken essence", "stock seasoning"),
    ),
    (
        ("howtocook", "howtocook-708eac43f7297750"),
        "ham sausage (composition unspecified)",
        ("ham sausage",),
    ),
    (
        ("howtocook", "howtocook-b435c11c8067498b"),
        "dried seaweed (species unspecified)",
        ("dried seaweed",),
    ),
    (
        ("howtocook", "howtocook-6aa1fa07f6c9c635"),
        "dried wheat noodles (composition unspecified)",
        ("dried wheat noodles",),
    ),
    (
        ("howtocook", "howtocook-c638d9f85df8f09c"),
        "buckwheat noodles (other grains unspecified)",
        ("buckwheat noodles",),
    ),
    (
        ("howtocook", "howtocook-c638d9f85df8f09c"),
        "chili crisp (composition unspecified)",
        ("chili crisp",),
    ),
    (
        ("howtocook", "howtocook-c8feda2006c4d215"),
        "masala blend (composition unspecified)",
        ("masala blend",),
    ),
    (
        ("basedcooking", "baked-mostaccioli"),
        "fra diavolo sauce (composition unspecified)",
        ("fradiavolo sauce", "fra diavolo sauce"),
    ),
]

OTHER_SEASONINGS = [
    (("wikibooks", "201244"), "pork chop seasoning blend", ("chop rub",)),
    (("wikibooks", "202317"), "poultry seasoning blend", ("poultry shake",)),
]


def test_publisher_exclusions_on_frozen_snapshot():
    for key, stored, exclusions in SOURCE_CASES:
        recipe = source_recipes()[key]
        assert stored in {line.ingredient.normalized_name for line in recipe.ingredients}
        assert recommendations.evaluate_recipe(recipe, MealSearchConstraints(budget=None))
        for exclusion in (stored, *exclusions):
            request = MealSearchConstraints(budget=None, excluded_ingredients=[exclusion])
            assert recommendations.evaluate_recipe(recipe, request) is None, (key, exclusion)


def test_other_publisher_seasonings_only_match_their_stored_names():
    for key, stored, (product,) in OTHER_SEASONINGS:
        recipe = source_recipes()[key]
        exact = MealSearchConstraints(budget=None, excluded_ingredients=[stored])
        alternative = MealSearchConstraints(budget=None, excluded_ingredients=[product])
        assert recommendations.evaluate_recipe(recipe, exact) is None
        assert recommendations.evaluate_recipe(recipe, alternative)


@pytest.mark.parametrize(
    ("excluded", "stored"),
    [
        ("mung bean sprout", "bean sprouts"),
        ("bean sprouts", "mung bean sprout"),
        ("black pepper", "pepper (color unspecified)"),
        ("white pepper", "pepper (color unspecified)"),
        ("black peppercorn", "peppercorns"),
        ("peppercorns", "black peppercorn"),
        ("grated coconut", "coconut"),
        ("bone-in chicken pieces", "chicken parts"),
        ("pecorino romano", "pecorino romano cheese"),
        ("mushrooms", "mushroom"),
        ("mushrooms", "dried shiitake mushroom"),
        ("mushroom", "enoki mushroom"),
        ("mushrooms", "mushroom stock"),
        ("coconut", "coconut milk"),
        ("tofu", "aburaage thin fried tofu"),
        ("soy sauce", "dark soy sauce"),
    ],
)
def test_specific_exclusions_cover_reviewed_uncertainty_and_aliases(excluded, stored):
    recipe = meal([requirement(), requirement(stored, optional=True)])
    request = MealSearchConstraints(budget=0, available_ingredients=["rice"])
    assert recommendations.evaluate_recipe(recipe, request)
    request = MealSearchConstraints(
        budget=0, available_ingredients=["rice"], excluded_ingredients=[excluded]
    )
    assert recommendations.safety_blockers(recipe, request) == {"explicit_exclusion"}


@pytest.mark.parametrize(
    ("excluded", "stored"),
    [
        ("black pepper", "bell pepper"),
        ("bell pepper", "black pepper"),
        ("pepper", "bell pepper"),
        ("black pepper", "white pepper"),
        ("black pepper", "green pepper (variety unspecified)"),
        ("coconut", "peanut"),
        ("peanut", "grated coconut"),
        ("mung bean sprout", "soybean sprout"),
        ("bean sprouts", "mung bean"),
        ("mushrooms", "vegetable stock"),
        ("romano cheese", "parmesan cheese"),
        ("firm tofu", "soft tofu"),
        ("tomato sauce", "tomato paste"),
        ("tahini", "sesame paste"),
        ("chop rub", "pork chop seasoning blend"),
        ("poultry shake", "poultry seasoning blend"),
        ("ground beef", "ground-beef substitute (composition unspecified)"),
    ],
)
def test_exclusions_do_not_expand_to_unrelated_or_unbound_names(excluded, stored):
    request = MealSearchConstraints(budget=None, excluded_ingredients=[excluded])
    assert recommendations.evaluate_recipe(meal([requirement(stored)]), request)


def test_exclusion_is_shared_by_ordinary_experimental_and_incomplete_cost_api(
    catalog_client, monkeypatch
):
    records = [
        meal([requirement("bell pepper", price="0")], id=1),
        meal([requirement("rice", price="0"), requirement("black pepper", optional=True)], id=2),
        meal([requirement("pepper (color unspecified)", price=None)], id=3),
        meal([requirement("bell pepper", price=None)], id=4),
    ]
    for service in (search, incomplete_costs):
        monkeypatch.setattr(service, "list_recipe_candidates", lambda *a, **kw: records)
    monkeypatch.setattr(
        search,
        "get_settings",
        lambda: SimpleNamespace(experimental_search_enabled=True, culinary_hybrid_enabled=True),
    )
    monkeypatch.setattr(
        search.culinary_hybrid, "refine", lambda _q, feasible, *_a: (feasible, None, None)
    )

    def post(path, **payload):
        response = catalog_client.post(f"/api/v1/recommendations{path}", json=payload)
        assert response.status_code == 200, response.text
        return response.json()

    for excluded, strict_ids, unresolved_ids in (([], {1, 2}, {3, 4}), (["pepper"], {1}, {4})):
        payload = {
            "budget": 300,
            "available_ingredients": ["rice", "black pepper"],
            "excluded_ingredients": excluded,
        }
        ordinary = post("", **payload)
        experimental = post("", **payload, search_mode="experimental", craving="crispy rice")
        browse = post("/incomplete-costs", **payload)
        assert experimental["applied_search_mode"] == "experimental"
        assert {row["id"] for row in ordinary["recommendations"]} == strict_ids
        assert {row["id"] for row in experimental["recommendations"]} == strict_ids
        assert {row["id"] for row in browse["recipes"]} == unresolved_ids
        assert browse["confirmed_price_revision"] == ordinary["confirmed_price_revision"]


def test_exclusion_aliases_do_not_change_pantry_credit_price_or_restriction_tags():
    recipe = meal([requirement("grated coconut", price="10")])
    constraints = MealSearchConstraints(
        budget=30, available_ingredients=["coconut"], restrictions=["peanut"]
    )
    result = recommendations.evaluate_recipe(recipe, constraints)
    assert result and result.estimated_additional_cost == 20
    assert not result.covered_ingredients
    assert [line.name for line in result.missing_ingredients] == ["grated coconut"]
    assert recommendations.safety_blockers(
        recipe, MealSearchConstraints(budget=None, restrictions=["vegan"])
    ) == {"diet_not_declared"}
