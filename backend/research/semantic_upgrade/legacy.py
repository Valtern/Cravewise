"""Frozen 0.7.1 query guard and representation for an independent baseline.

Keep these prospective comparison inputs stable when the serving implementation
changes. Model weights and vectors are separately pinned by content/revision.
"""

import hashlib
import re

REPRESENTATION = "recipe-evidence-v1"
STOP = set(
    "i want would like something a an the to eat meal food please for with and that is it".split()
)
VAGUE = {"good", "nice", "tasty", "yummy", "anything", "whatever", "dinner", "lunch"}
RESTRICTION = re.compile(r"\b(no|without|avoid|allerg\w*|vegan|vegetarian)\b|\b\w+[- ]free\b", re.I)


def query_status(query: str) -> str | None:
    if not query:
        return "empty"
    if RESTRICTION.search(query):
        return "restriction_guidance"
    words = set(re.findall(r"[a-z0-9]+", query.casefold())) - STOP
    return "vague" if not words - VAGUE else None


def recipe_text(recipe) -> str:
    names = sorted({line.ingredient.normalized_name for line in recipe.ingredients})
    method = re.split(
        r"(?m)^\s*(?:Adapted from Wikibooks contributors:|Source:|Source publication:|License:)",
        recipe.instructions,
        maxsplit=1,
    )[0].strip()
    return (f"{recipe.name}. Ingredients: {', '.join(names)}. Preparation: {method}")[:6000]


def fingerprint(text: str) -> str:
    return hashlib.sha256((REPRESENTATION + "\n" + text).encode()).hexdigest()
