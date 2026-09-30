"""Shared catalog identity, units and declared restriction tags."""

from typing import Literal, get_args

Unit = Literal["g", "ml", "piece"]
UNITS = frozenset(get_args(Unit))
RESTRICTION_TAGS = {
    "contains-pork",
    "contains-beef",
    "contains-chicken",
    "contains-seafood",
    "contains-dairy",
    "contains-egg",
    "contains-peanut",
    "contains-soy",
    "contains-gluten",
}
ANIMAL_TAGS = {"contains-pork", "contains-beef", "contains-chicken", "contains-seafood"}


def normalize_name(value: str) -> str:
    return " ".join(value.lower().split())
