import pytest

from research.culinary_cards.compiler import catalog_sources, make_card, parse_reply, source_prompt


def test_source_preserves_ordered_measures_and_every_step():
    snap = {
        "ingredients": [{"ingredient": {"id": 1, "name": "oil"}}],
        "recipes": [
            {
                "recipe": {"id": 17, "name": "Fish noodles", "instructions": "Lightly rinse."},
                "lines": [{"ingredient_id": 1, "source_measure": "1 tbsp fragrant oil"}],
                "import": {
                    "source": "test",
                    "external_id": "101",
                    "data": {
                        "ingredients": [
                            {"canonical": "fish", "source_measure": "2 whole fish"},
                            {"canonical": "oil", "source_measure": "1 tbsp fragrant oil"},
                        ],
                        "instructions": "Rinse cold.\n" + "Cook. " * 1500 + "\nReheat and serve.",
                    },
                },
            }
        ],
    }
    (source,) = catalog_sources(snap)
    reply = {"abstract": "Fish noodles in broth.", "aliases": [], "explicit": {}, "inferred": {}}
    card = make_card(source, reply)
    assert card["recipe_id"] == 17
    assert card["source_key"] == "test:101"
    assert source["instructions"].endswith("Reheat and serve.")
    assert "Cook. " * 1500 in source_prompt(source)
    assert [line["measure"] for line in source["ingredients"]] == [
        "2 whole fish",
        "1 tbsp fragrant oil",
    ]
    source["instructions"] += " Immediately."
    assert card["source_sha256"] != make_card(source, reply)["source_sha256"]


def test_typed_facets_default_to_unknown_and_reject_eligibility():
    output = {
        "abstract": "Warm fish noodles in broth.",
        "aliases": [],
        "explicit": {"serving_temp": "warm"},
        "inferred": {"component_roles": [["fish", "topping"]]},
    }
    card = make_card({"recipe_id": 4, "source_key": None}, output)
    assert card["facets"]["serving_temp"] == {"value": "warm", "evidence_tier": "explicit"}
    assert card["facets"]["spice"] == {"value": None, "evidence_tier": "unknown"}
    assert card["facets"]["component_roles"]["value"] == [{"component": "fish", "role": "topping"}]
    output["explicit"]["allergens"] = []
    with pytest.raises(ValueError, match="facet"):
        make_card({"recipe_id": 4, "source_key": None}, output)


def test_reply_rejects_duplicate_keys_and_hard_claims():
    with pytest.raises(ValueError, match="Duplicate"):
        parse_reply('{"abstract":"a","abstract":"b"}')
    with pytest.raises(ValueError, match="eligibility"):
        make_card(
            {"recipe_id": 2, "source_key": None},
            {
                "abstract": "A gluten-free dish.",
                "aliases": [],
                "explicit": {},
                "inferred": {},
            },
        )


def test_invalid_optional_facet_is_unknown_and_authored_metadata_is_explicit():
    rejected = []
    card = make_card(
        {"recipe_id": 8, "source_key": None, "native_title": "冷麵", "cuisine": "Korean"},
        {
            "abstract": "Thin noodles in an icy broth.",
            "aliases": ["cold noodles"],
            "explicit": {},
            "inferred": {"serving_temp": "icy", "cuisine": "Japanese", "readiness_minutes": 20},
        },
        rejected,
    )
    assert rejected == ["serving_temp", "readiness_minutes"]
    assert card["facets"]["serving_temp"] == {"value": None, "evidence_tier": "unknown"}
    assert card["facets"]["cuisine"] == {"value": "Korean", "evidence_tier": "explicit"}
    assert card["aliases"] == ["cold noodles", "冷麵"]
