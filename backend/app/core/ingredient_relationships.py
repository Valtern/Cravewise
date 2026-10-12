"""Pinned culinary form advice, deliberately excluded from hard matching."""

import json
from functools import cache
from pathlib import Path


@cache
def _relationships() -> dict[str, tuple[str, ...]]:
    data = json.loads(
        (Path(__file__).parents[1] / "data/ingredient_relationships.json").read_text(
            encoding="utf-8"
        )
    )
    return {
        name: tuple(sorted(set(group["members"]) - {name}))
        for group in data["groups"]
        for name in group["members"]
    }


def related_forms(name: str) -> list[str]:
    return list(_relationships().get(name, ()))
