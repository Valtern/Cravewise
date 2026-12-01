"""Discover literal title matches and source-backed choices for Experimental.

Pass the complete eligible iterable in rank order. Each item supplies a stable,
unique ID, its stored title, canonical ingredient labels, and its complete original
instructions as text or ordered steps. Preserve qualifiers when adapting the
catalog. Existing eligibility and request-status handling stay with the caller.

Title hits support literal lookup. Preparation and dietary claims require their
own evidence. The optional question supports two English forms, such as
"chicken or tofu curry" and "chicken curry or tofu curry". Both witnesses must
have the corresponding exact title, list the selected ingredient, explicitly add
it to the shared dish, and then serve that dish. The first qualifying item for
each branch wins, and options appear in the user's order.

Source verification accepts a short, fixed set of imperative sentences. Unknown
steps, variants, substitutions, and uncertain binding cause abstention. This
deliberately trades catalog coverage for a checkable witness. Ingredient labels
and quoted instructions support the choice of a main ingredient. Dietary safety
and trace ingredients remain within the caller's validated controls.

>>> chicken = dict(id=1, name="Chicken Curry", ingredients=["Chicken"],
...                instructions="Stir the cooked chicken into the curry. Serve hot.")
>>> tofu = dict(id=2, name="Tofu Curry", ingredients=["Tofu"],
...             instructions=["Heat the oil.", "Add the tofu to the curry.", "Serve."])
>>> choice = discover("chicken or tofu curry", iter([tofu, chicken])).clarification
>>> [option.recipe_id for option in choice.options]
[1, 2]
>>> choice.options[1].incorporation
'Add the tofu to the curry'
>>> discover("tofu curry or chicken curry", [chicken, tofu]).clarification.options[0].recipe_id
2

A title anywhere in the eligible iterable can resolve an apparent alternative.

>>> fillers = [dict(chicken, id=i, name="Lentil Soup") for i in range(3, 8)]
>>> named = dict(chicken, id=8, name="Chicken or Tofu Curry")
>>> result = discover("chicken or tofu curry", [chicken, tofu, *fillers, named])
>>> result.title_matches
(TitleMatch(recipe_id=8, title='Chicken or Tofu Curry'),)
>>> result.clarification is None
True
>>> parenthesized = dict(named, name="Chicken (or Tofu) Curry")
>>> discover("chicken or tofu curry", [chicken, tofu, parenthesized]).clarification is None
True
>>> standalone = dict(named, name="Chicken")
>>> discover("chicken or tofu curry", [chicken, tofu, standalone]).clarification is None
True

Restrictions, unsupported context, and source contradictions cause abstention.

>>> for query in ("no chicken or tofu curry", "chicken or tofu curry without cream",
...               "chicken or tofu curry peanut allergy", "crisp chicken or tofu curry",
...               "chicken or tofu curry or beef curry", "雞肉或豆腐咖哩"):
...     assert discover(query, [chicken, tofu]) == Discovery()
>>> for source in ("Add the tofu to the curry if desired. Serve hot.",
...                "For a variation. Add the tofu to the curry. Serve hot.",
...                "Add the tofu to the sauce. Serve hot.",
...                "Add the tofu to the curry. Remove the tofu. Serve hot.",
...                "Add the tofu to the curry. Serve the rice.",
...                "The tofu is fried. Serve hot."):
...     altered = dict(tofu, instructions=source)
...     assert discover("chicken or tofu curry", [chicken, altered]).clarification is None
>>> mixed = dict(chicken, ingredients=["Chicken", "bean-curd"])
>>> discover("chicken or tofu curry", [mixed, tofu]).clarification is None
True
>>> discover("chicken or tofu curry", [chicken]).clarification is None
True
>>> discover("chicken or tofu curry", [chicken, dict(tofu, id=1)]).clarification is None
True
"""

from collections.abc import Iterable, Sequence
from typing import NamedTuple, TypedDict


class Candidate(TypedDict):
    id: int | str
    name: str
    ingredients: Sequence[str]
    instructions: str | Sequence[str]


class TitleMatch(NamedTuple):
    recipe_id: int | str
    title: str


class Witness(NamedTuple):
    recipe_id: int | str
    title: str
    ingredient: str
    incorporation: str
    serving: str


class Clarification(NamedTuple):
    question: str
    options: tuple[Witness, Witness]


class Discovery(NamedTuple):
    title_matches: tuple[TitleMatch, ...] = ()
    clarification: Clarification | None = None


# Alternate labels only veto a witness. A positive match requires the exact
# canonical label requested and an explicit incorporation step.
_BRANCH_LABELS = {
    "beef": ("beef", "veal", "oxtail"),
    "chicken": ("chicken", "poultry", "rooster"),
    "lamb": ("lamb", "mutton"),
    "paneer": ("paneer", "panir"),
    "pork": ("pork", "bacon", "ham", "lard", "pancetta", "prosciutto"),
    "tofu": ("tofu", "bean curd", "beancurd", "soy curd", "doufu"),
}
_DISHES = {"curry", "stew"}
_RESTRICTIONS = {
    "allergen",
    "allergens",
    "allergic",
    "allergies",
    "allergy",
    "anaphylaxis",
    "avoid",
    "except",
    "exclude",
    "excluding",
    "free",
    "intolerance",
    "intolerant",
    "never",
    "neither",
    "no",
    "nor",
    "not",
    "omit",
    "without",
}
_CONDITIONAL_LABELS = {"alternative", "if", "optional", "optionally", "or", "substitute"}
_NEUTRAL_STEPS = {
    "heat oil",
    "heat the oil",
    "heat oil in a pan",
    "heat the oil in a pan",
    "add curry paste",
    "add the curry paste",
    "add coconut milk",
    "add the coconut milk",
    "bring to a simmer",
    "simmer",
    "simmer until cooked through",
    "simmer until heated through",
    "stir well",
}
_SERVING_STEPS = {"serve", "serve hot", "serve warm"}


def _plain_words(text: str) -> str:
    words = text.lower().split()
    if text.isascii() and all(word.isalpha() for word in words):
        return " ".join(words)
    return ""


def _label_words(text: str) -> str:
    # Punctuation-insensitive matching is used only for vetoes.
    letters = "".join(char if char.isalnum() else " " for char in text.lower())
    return " ".join(letters.split())


def _read_choice(query: str) -> tuple[str, str, str, bool] | None:
    left, separator, right = query.partition(" or ")
    right_words = right.split()
    if not separator or len(right_words) != 2:
        return None

    second, dish = right_words
    abbreviated = " " not in left
    first = left.removesuffix(f" {dish}")
    if dish in _DISHES and first in _BRANCH_LABELS and second in _BRANCH_LABELS:
        if first != second:
            return first, second, dish, abbreviated
    return None


def _instruction_witness(
    instructions: str | Sequence[str], ingredient: str, dish: str
) -> tuple[str, str] | None:
    steps = (instructions,) if isinstance(instructions, str) else instructions
    sentences = tuple(
        sentence.strip() for step in steps for sentence in step.strip().removesuffix(".").split(".")
    )
    if len(sentences) < 2 or _plain_words(sentences[-1]) not in _SERVING_STEPS:
        return None

    portions = (ingredient, f"the {ingredient}", f"cooked {ingredient}", f"the cooked {ingredient}")
    expected = {f"add {portion} to the {dish}" for portion in portions}
    expected.update(f"stir {portion} into the {dish}" for portion in portions)

    # Check the whole source so a matching line inside a variation or followed
    # by removal cannot serve as an unconditional witness.
    incorporation = None
    for sentence in sentences[:-1]:
        words = _plain_words(sentence)
        if words in _NEUTRAL_STEPS:
            continue
        if words not in expected or incorporation is not None:
            return None
        incorporation = sentence

    if incorporation is not None:
        return incorporation, sentences[-1]
    return None


def _witness(item: Candidate, ingredient: str, other: str, dish: str) -> Witness | None:
    label = next(
        (label for label in item["ingredients"] if _plain_words(label) == ingredient),
        None,
    )
    if label is None:
        return None

    for stored_label in item["ingredients"]:
        normalized = _label_words(stored_label)
        if _CONDITIONAL_LABELS.intersection(normalized.split()):
            return None
        if any(term in normalized for term in _BRANCH_LABELS[other]):
            return None

    source = _instruction_witness(item["instructions"], ingredient, dish)
    if source is not None:
        return Witness(item["id"], item["name"], label, *source)
    return None


def discover(craving: str, eligible: Iterable[Candidate]) -> Discovery:
    """Return catalogue title hits and, when supported, one optional question."""
    query = _plain_words(craving)
    if not query or _RESTRICTIONS.intersection(query.split()):
        return Discovery()

    choice = _read_choice(query)
    branches = {}
    if choice is not None:
        first, second, dish, abbreviated = choice
        branches = {f"{first} {dish}": (first, second), f"{second} {dish}": (second, first)}

    title_matches = []
    witnesses: dict[str, Witness] = {}
    ambiguous = False
    for item in eligible:
        title = _plain_words(item["name"])
        if title == query:
            title_matches.append(TitleMatch(item["id"], item["name"]))

        if choice is None or ambiguous:
            continue
        label = _label_words(item["name"])
        if f" {query} " in f" {label} " or (abbreviated and label == first):
            ambiguous = True
            continue

        if title in branches:
            ingredient, other = branches[title]
            if ingredient not in witnesses:
                witness = _witness(item, ingredient, other, dish)
                if witness is not None:
                    witnesses[ingredient] = witness

    if choice is None or ambiguous or len(witnesses) != 2:
        return Discovery(tuple(title_matches))

    options = witnesses[first], witnesses[second]
    if options[0].recipe_id == options[1].recipe_id:
        return Discovery(tuple(title_matches))
    return Discovery(
        tuple(title_matches), Clarification(f"Which {dish} would you prefer?", options)
    )
