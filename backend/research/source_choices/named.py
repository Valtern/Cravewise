"""Resolve an explicit choice only when both entire dish names identify different eligible cards."""

import re
import unicodedata
from dataclasses import dataclass

from app.services.semantic import query_status


def name_key(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


@dataclass(frozen=True)
class Option:
    recipe_id: int
    title: str


def branches(query):
    text = name_key(query).rstrip(" ?!.")
    if query_status(text) == "restriction_guidance":
        return None
    between = re.fullmatch(
        r"(?:i(?: am|'m) (?:torn|deciding) between|"
        r"i (?:cannot|can't) (?:choose|decide) between) (.+) and (.+)",
        text,
    )
    if between:
        return between.groups()
    text = re.sub(
        r"^(?:should i (?:make|cook|have)|i(?:'d like| want| feel like)|i(?:'m| am) craving) ",
        "",
        text,
    ).removeprefix("either ")
    parts = text.split(" or ")
    return tuple(parts) if len(parts) == 2 and all(parts) else None


def discover(query, eligible):
    pair = branches(query)
    if pair is None or pair[0] == pair[1]:
        return None
    witnesses = {term: [] for term in pair}
    for recipe in eligible:
        term = name_key(recipe.name)
        if term in witnesses:
            witnesses[term].append(Option(recipe.id, recipe.name))
    if any(len(items) != 1 for items in witnesses.values()):
        return None
    left, right = (witnesses[term][0] for term in pair)
    return (left, right) if left.recipe_id != right.recipe_id else None


def answer(query, chosen_id, ranked):
    """Recompute options from the current feasible set before accepting an answer."""
    options = discover(query, ranked)
    if options is None or chosen_id not in {option.recipe_id for option in options}:
        return ranked
    return sorted(ranked, key=lambda recipe: recipe.id != chosen_id)
