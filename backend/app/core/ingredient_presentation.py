"""Editorial pantry metadata, excluded from identity/price/feasibility decisions."""

import json
from functools import cache
from pathlib import Path


@cache
def presentation_catalog():
    data = json.loads(
        (Path(__file__).parents[1] / "data/ingredient_presentation.json").read_text(
            encoding="utf-8"
        )
    )
    if data["schema"] != "ingredient-presentation-v1":
        raise ValueError("Unsupported ingredient presentation catalog")
    return data


def ingredient_presentation(canonical: str) -> dict:
    return presentation_catalog()["ingredients"].get(
        canonical,
        {
            "display_name": canonical[:1].upper() + canonical[1:],
            "category": "Other ingredients",
            "aliases": [],
            "recipe_count": 0,
            "common_rank": None,
            "substitution_advice": [],
        },
    )
