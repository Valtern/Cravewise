"""Reviewed literal matches for explicit exclusions in the local catalog.

Source cross-check and Astra 1067 evidence cover the publisher wordings below.
These matches do not change pantry identity, prices, or restriction tags.
"""

# Equivalent labels, including alternate spellings of the same unknown identity.
_SYNONYMS = (
    ("bean sprout", "bean sprouts"),
    ("buckwheat noodles", "buckwheat noodles (other grains unspecified)"),
    ("char siu", "char siu (composition unspecified)"),
    ("cheese", "cheese (type unspecified)"),
    ("chicken meat", "chicken meat (cut unspecified)"),
    ("chicken parts", "chicken pieces"),
    ("chili crisp", "chili crisp (composition unspecified)"),
    ("chiltomate", "chiltomate (composition unspecified)"),
    ("culinary starch", "culinary starch (botanical source unspecified)"),
    ("dashi", "dashi (composition unspecified)"),
    ("deli turkey", "deli turkey (composition unspecified)"),
    ("dried glass noodles", "dried glass noodles (starch unspecified)"),
    ("dried pasta", "dried pasta (shape unspecified)"),
    ("dried seaweed", "dried seaweed (species unspecified)"),
    ("dried wheat noodles", "dried wheat noodles (composition unspecified)"),
    ("fra diavolo sauce", "fradiavolo sauce", "fra diavolo sauce (composition unspecified)"),
    ("fruit chutney", "fruit chutney (composition unspecified)"),
    ("green pepper", "green peppers", "green pepper (variety unspecified)"),
    ("ground-beef substitute", "ground-beef substitute (composition unspecified)"),
    ("ham sausage", "ham sausage (composition unspecified)"),
    ("masala blend", "masala blend (composition unspecified)"),
    ("mung bean sprout", "mung bean sprouts"),
    ("mushroom", "mushrooms", "mushroom (species unspecified)"),
    ("pecorino romano", "pecorino romano cheese"),
    ("pepper", "pepper (color unspecified)"),
    ("peppercorn", "peppercorns"),
    ("rice wine", "rice wine (type unspecified)"),
    ("salad dressing", "salad dressing (composition unspecified)"),
    ("stock seasoning", "stock seasoning (composition unspecified)"),
    ("tortilla", "tortillas", "tortilla (grain unspecified)"),
    ("white wheat flour", "white wheat flour (strength unspecified)"),
    ("whole fish", "whole fish (species unspecified)"),
)

# A broad exclusion covers these reviewed narrower stored names.
_FAMILIES = {
    "bean sprouts": ("mung bean sprout",),
    "chicken pieces": ("bone-in chicken pieces",),
    "coconut": (
        "grated coconut",
        "fresh coconut flesh",
        "desiccated coconut",
        "unsweetened shredded coconut",
        "coconut milk",
        "coconut flour",
        "coconut oil",
    ),
    "dashi": ("dashi stock", "dashi stock concentrate (form unspecified)"),
    "flour": ("white wheat flour", "plain flour"),
    "glass noodles": ("dried glass noodles",),
    "miso paste": ("white miso", "red miso", "barley miso"),
    # BasedCooking easy-chicken-and-rice-casserole and Wikibooks 132729 say mushrooms.
    "mushroom": (
        "canned mushroom",
        "canned mushroom pieces",
        "shiitake mushroom",
        "enoki mushroom",
        "king oyster mushroom",
        "shiitake mushroom stem",
        "dried porcini mushroom",
        "portobello mushroom",
        "maitake mushroom",
        "dried shiitake mushroom",
        "oyster mushroom",
        "white shimeji mushroom",
        "straw mushroom",
        "mushroom stock",
        "condensed cream of mushroom soup",
        "shiitake soaking liquid",
    ),
    "penne": ("dried penne",),
    # Black and white pepper are spice labels. Capsicum names have separate identities.
    "pepper": ("black pepper", "black peppercorn", "white pepper", "peppercorns"),
    "peppercorns": ("black peppercorn",),
    # Wikibooks 210770 links the publisher's Romano to Pecorino Romano.
    "romano cheese": ("pecorino romano",),
    "soy sauce": (
        "reduced-sodium soy sauce",
        "tamari soy sauce",
        "korean soup soy sauce",
        "light soy sauce",
        "dark soy sauce",
    ),
    "starch": ("culinary starch",),
    "tofu": (
        "firm tofu",
        "medium-firm tofu",
        "soft tofu",
        "extra firm tofu",
        "silken tofu",
        "aburaage thin fried tofu",
        "atsuage thick fried tofu",
        "freeze-dried tofu",
    ),
    "tomato sauce": ("canned tomato sauce",),
}

# A specific exclusion can withhold these stored unknowns. Keep this separate
# from the family direction so a specific exclusion never inherits siblings.
_POSSIBLE_IDENTITIES = {
    "bean sprouts": ("mung bean sprout",),
    "chicken meat (cut unspecified)": ("boneless skinless chicken",),
    "chicken pieces": ("bone-in chicken pieces",),
    "coconut": ("grated coconut",),
    "pepper (color unspecified)": ("black pepper", "white pepper"),
    # Wikibooks 20265 says peppercorns and was previously stored as black peppercorn.
    "peppercorns": ("black peppercorn",),
    "romano cheese": ("pecorino romano",),
    "stock seasoning (composition unspecified)": ("chicken essence",),
}

# The shared stored name is broader than the publisher's product. Bind these
# matches to the archived publisher record and require the stored ingredient.
_PUBLISHER_WORDINGS = {
    ("usda", "icn-home-171376"): ("sesame paste", "tahini"),
    ("wikibooks", "48584"): ("fresh coconut flesh", "grated coconut"),
    ("wikibooks", "72550"): ("sesame paste", "tahini"),
    ("wikibooks", "191154"): ("sesame paste", "tahini"),
    ("wikibooks", "191218"): ("sesame paste", "tahini"),
    ("wikibooks", "10428"): ("sesame paste", "tahini"),
    ("wikibooks", "200471"): ("pork chop seasoning blend", "chop rub"),
    ("wikibooks", "207337"): ("poultry seasoning blend", "poultry shake"),
}


def _exclusion_index():
    synonyms = {name: group for group in _SYNONYMS for name in group}
    blocked_by = {name: set(group) for name, group in synonyms.items()}
    pairs = [(stored, excluded) for excluded, forms in _FAMILIES.items() for stored in forms]
    pairs.extend(
        (stored, excluded) for stored, forms in _POSSIBLE_IDENTITIES.items() for excluded in forms
    )
    for stored, excluded in pairs:
        for name in synonyms.get(stored, (stored,)):
            blocked_by.setdefault(name, set()).update(synonyms.get(excluded, (excluded,)))
    return blocked_by


_BLOCKED_BY = _exclusion_index()


def matches_exclusion(
    ingredient_names: set[str], excluded: set[str], source_key: tuple[str, str] | None
) -> bool:
    """Match normalized names without expanding families transitively."""
    if ingredient_names & excluded:
        return True
    if any(not excluded.isdisjoint(_BLOCKED_BY.get(name, ())) for name in ingredient_names):
        return True
    if source_key and (wording := _PUBLISHER_WORDINGS.get(source_key)):
        stored, requested = wording
        return stored in ingredient_names and requested in excluded
    return False
