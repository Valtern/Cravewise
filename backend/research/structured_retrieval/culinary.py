"""Transparent relation-aware culinary prototype, never an eligibility filter.

Closed vocabulary and explicit argument patterns deliberately abstain on
unestablished sensory properties. This is not a complete semantic-role parser.
"""

import re
from dataclasses import asdict, dataclass

from research.representation_study.representations import method_text

VOCAB = {
    "method": {
        "grilled": r"grill\w*",
        "baked": r"bak(?:e|ed|ing)",
        "roasted": r"roast\w*",
        "fried": r"(?:deep[- ]?)?fr(?:y|ied|ying)",
        "stir-fried": r"stir[- ]?fr(?:y|ied|ying)",
        "steamed": r"steam\w*",
        "boiled": r"boil\w*",
        "simmered": r"simmer\w*",
        "braised": r"brais\w*",
        "poached": r"poach\w*",
        "seared": r"sear\w*",
        "smoked": r"smok(?:ed|ing)",
        "blended": r"blend\w*|pur[eé]e\w*",
        "fermented": r"ferment\w*",
    },
    "texture": {
        "crispy": r"crisp(?:y|ier|iest)?",
        "crunchy": r"crunch\w*",
        "creamy": r"creamy|creaminess",
        "smooth": r"smooth|velvety",
        "silky": r"silky|silken",
        "tender": r"tender",
        "soft": r"soft(?:ened)?",
        "flaky": r"flak(?:y|es|e)",
        "chewy": r"chewy",
        "sticky": r"sticky",
        "fluffy": r"fluffy",
        "juicy": r"juicy",
    },
    "flavor": {
        "sweet": r"sweet",
        "sour": r"sour",
        "tangy": r"tangy|tart",
        "spicy": r"spicy|piquant",
        "savory": r"savou?ry|umami",
        "smoky": r"smoky|smokey",
        "numbing": r"numbing",
        "bitter": r"bitter",
        "salty": r"salty",
    },
    "richness": {"light": r"light", "heavy": r"heavy|rich", "greasy": r"greasy|oily"},
    "temperature": {"cold": r"cold|chilled", "hot": r"hot", "warm": r"warm"},
    "dish": {
        word: word + r"s?"
        for word in (
            "soup",
            "stew",
            "salad",
            "curry",
            "risotto",
            "pasta",
            "noodle",
            "rice",
            "taco",
            "burrito",
            "wrap",
            "pizza",
            "sandwich",
            "casserole",
            "pancake",
            "cake",
            "bread",
            "pie",
            "pudding",
            "cookie",
            "omelet",
            "dumpling",
            "sushi",
            "porridge",
            "congee",
            "smoothie",
        )
    },
    "cuisine": {
        word: word
        for word in (
            "japanese",
            "korean",
            "chinese",
            "thai",
            "vietnamese",
            "indian",
            "italian",
            "mexican",
            "french",
            "greek",
            "spanish",
            "american",
            "taiwanese",
        )
    },
}
FOODS = {
    "chicken": r"chicken",
    "turkey": r"turkey",
    "duck": r"duck",
    "beef": r"beef",
    "pork": r"pork|bacon|ham",
    "lamb": r"lamb|mutton",
    "fish": r"fish|salmon|cod|tuna|trout|carp|bream|mackerel|snapper|haddock",
    "shrimp": r"shrimp|prawn",
    "seafood": r"seafood|shellfish|scallop|mussel|clam",
    "meat": r"meat",
    "tofu": r"tofu",
    "egg": r"eggs?",
    "mushroom": r"mushrooms?",
    "bean": r"beans?",
    "potato": r"potatoes?|potato",
    "tomato": r"tomatoes?|tomato",
    "cabbage": r"cabbage|bok choy|napa",
    "lettuce": r"lettuce|greens",
    "carrot": r"carrots?",
    "broccoli": r"broccoli",
    "squash": r"squash|pumpkin",
    "spinach": r"spinach",
    "onion": r"onions?",
    "garlic": r"garlic",
    "rice": r"rice",
    "pasta": r"pasta|spaghetti|macaroni|penne",
    "noodle": r"noodles?|soba|somen|udon",
    "bread": r"bread|toast",
    "vegetable": r"vegetables?",
    "fruit": r"fruit|apple|cherry|pineapple|pear",
    "sauce": r"sauce|dressing|marinade|gravy|vinaigrette|broth|glaze",
    "oil": r"oil|butter",
    "water": r"water",
    "seasoning": r"paprika|salt|pepper|sugar|spice",
}
PATTERNS = {
    dim: {value: re.compile(r"\b(?:" + pattern + r")\b", re.I) for value, pattern in items.items()}
    for dim, items in {**VOCAB, "ingredient": FOODS}.items()
}
STAPLES = {"pasta", "noodle", "rice", "bread"}
PROTEINS = {"chicken", "turkey", "duck", "beef", "pork", "lamb", "fish", "shrimp", "seafood"}
NEGATION = re.compile(r"\b(?:not|no|without|never)\s+(?:very\s+)?$", re.I)
PREPARATION = re.compile(r"\b(?:wash|rinse|soak|drain|peel)\w*\b", re.I)
STORAGE = re.compile(r"storage|hold at|critical control|control point|leftover|store\b", re.I)
OPTIONAL = re.compile(r"optional|if desired|garnish|sprinkle|tip:|try (?:it )?with", re.I)
SERVING = re.compile(r"\b(?:serve|served|serving|eat|eaten)\b", re.I)


@dataclass(frozen=True)
class Fact:
    dimension: str
    value: str
    patient: str
    role: str
    evidence: str
    negated: bool = False


def mentions(text, dimensions=None):
    found = []
    for dim in dimensions or PATTERNS:
        for value, pattern in PATTERNS[dim].items():
            for match in pattern.finditer(text):
                found.append((match.start(), match.end(), dim, value, match.group()))
    # Stir-fried is one action, not both an independent fry and stir-fry event.
    return sorted(
        row
        for row in found
        if not (
            row[2:4] == ("method", "fried")
            and any(
                other[2:4] == ("method", "stir-fried") and other[0] <= row[0] < other[1]
                for other in found
            )
        )
    )


def patient_for(text, end, *, default="unknown", query=False):
    tail = text[end:]
    tail = re.split(r"[,;.!?]|\b(?:with|and|then|over|on|in)\b", tail, maxsplit=1, flags=re.I)[0]
    tail = " ".join(tail.split()[:7])
    food = mentions(tail, ["ingredient"])
    if any(row[3] == "sauce" for row in food):
        return "sauce"
    if query and mentions(tail, ["dish"]):
        return "dish"
    if food:
        return food[0][3]
    if tail and not re.match(r"(?:for|until|gently|slowly|briefly|\d)\b", tail, re.I):
        return "unknown"
    return default


def decompose(query):
    """Only explicit recognized spans; do not generate absent craving attributes."""
    if not re.search(r"[a-zA-Z]", query) or re.search(r"\bor\b", query, re.I):
        return []
    result = []
    for start, end, dim, value, span in mentions(query):
        if dim == "ingredient" and value in STAPLES:
            continue
        prefix = query[max(0, start - 25) : start]
        # 'not too salty' does not establish a categorical no-salt preference.
        if re.search(r"\bnot\s+too\s*$", prefix, re.I):
            continue
        negated = bool(NEGATION.search(prefix))
        patient = patient_for(query, end, default="dish", query=True)
        if dim in {"dish", "cuisine", "ingredient"}:
            patient = value if dim == "ingredient" else "dish"
        elif dim == "temperature" and patient != "sauce":
            patient = "dish"
        result.append(Fact(dim, value, patient, "requested", span, negated))
    for duration in re.finditer(
        r"\b(?:under|within|less than|up to)\s+(\d+)\s*(minutes?|mins?)\b", query, re.I
    ):
        result.append(Fact("minutes", duration[1], "dish", "requested", duration[0]))
    return list(dict.fromkeys(result))


def clauses(method):
    # Keep verbatim spans and split independent actions before argument binding.
    parts = re.split(
        r"\n+|(?<=[.!?;])\s+|,?\s+\b(?:and|then)\s+(?=(?:steam|fry|grill|bake|roast|"
        r"boil|simmer|braise|poach|sear|blend|serve|wash|rinse)\b)",
        method,
        flags=re.I,
    )
    return [part.strip() for part in parts if part.strip()]


def extract(recipe):
    facts = []
    title = recipe.name
    title_patients = {row[3] for row in mentions(title, ["ingredient"]) if row[3] != "sauce"}
    default = next(iter(title_patients)) if len(title_patients) == 1 else "unknown"
    ingredients = [
        line.ingredient.normalized_name for line in recipe.ingredients if not line.is_optional
    ]
    for name in ingredients:
        for _, _, _, value, span in mentions(name, ["ingredient"]):
            component = bool(PATTERNS["ingredient"]["sauce"].search(name))
            facts.append(
                Fact(
                    "ingredient",
                    value,
                    "sauce" if component else value,
                    "sauce" if component else "ingredient",
                    span,
                )
            )
    data = recipe.import_record.data if recipe.import_record else {}
    for cuisine in data.get("semantic_metadata", {}).get("cuisines", []):
        for _, _, _, value, span in mentions(cuisine, ["cuisine"]):
            facts.append(Fact("cuisine", value, "dish", "dish", span))
    # Titles explicitly describe their named dish. Methods do not receive the
    # same privilege: a cold washing step is not a cold dish.
    for start, end, dim, value, _ in mentions(title, list(VOCAB)):
        patient = patient_for(title, end, default=default, query=True)
        if dim in {"dish", "cuisine", "temperature"}:
            patient = "dish"
        elif dim in {"texture", "flavor", "richness"} and patient == "unknown":
            patient = "dish"
        if dim == "temperature" and value == "hot":
            continue  # hot dish names can mean spicy rather than serving heat
        facts.append(Fact(dim, value, patient, "dish", title, bool(NEGATION.search(title[:start]))))
    active = default
    for clause in clauses(method_text(recipe)):
        role = "ingredient"
        if STORAGE.search(clause):
            role = "storage"
        elif OPTIONAL.search(clause):
            role = "garnish"
        elif PREPARATION.search(clause):
            role = "preparation"
        elif PATTERNS["ingredient"]["sauce"].search(clause):
            role = "sauce"
        foods = mentions(clause, ["ingredient"])
        for start, end, dim, value, _ in mentions(
            clause, ["method", "texture", "flavor", "richness", "temperature"]
        ):
            local = [food[3] for food in foods if food[0] < start]
            patient = patient_for(clause, end, default=local[-1] if local else active)
            if dim != "method" and patient == "unknown" and foods:
                patient = foods[-1][3]
            fact_role = role
            if dim == "temperature":
                fact_role = (
                    "dish"
                    if SERVING.search(clause) and role not in {"storage", "preparation", "garnish"}
                    else "intermediate"
                )
                if fact_role == "dish" and patient != "sauce":
                    patient = "dish"
            elif dim in {"texture", "flavor", "richness"}:
                # Ingredient adjectives alone remain ingredient properties.
                # No new sensory property is inferred from a cooking action.
                if role == "ingredient" and patient == "unknown":
                    fact_role = "unknown"
            facts.append(
                Fact(dim, value, patient, fact_role, clause, bool(NEGATION.search(clause[:start])))
            )
        if foods and role == "ingredient":
            active = foods[-1][3]
    if recipe.prep_minutes is not None:
        facts.append(
            Fact("minutes", str(recipe.prep_minutes), "dish", "metadata", str(recipe.prep_minutes))
        )
    return list(dict.fromkeys(facts))


def compatible(patient, wanted):
    if wanted == "dish":
        return patient == "dish"
    if wanted == "meat":
        return patient in PROTEINS - {"fish", "shrimp", "seafood"}
    if wanted == "seafood":
        return patient in {"fish", "shrimp", "seafood"}
    return patient == wanted


def match(facet, facts, *, relational=True):
    relevant = [fact for fact in facts if fact.dimension == facet.dimension]
    if relational:
        relevant = [
            fact
            for fact in relevant
            if fact.role not in {"storage", "preparation", "garnish", "intermediate", "unknown"}
            and compatible(fact.patient, facet.patient)
        ]
    if facet.dimension == "minutes":
        if not relevant:
            return 0
        return 1 if float(relevant[0].value) <= float(facet.value) else -1
    same = [fact for fact in relevant if fact.value == facet.value]
    if any(fact.negated == facet.negated for fact in same):
        return 1
    if same:
        return -1
    if facet.dimension == "temperature" and any(
        not fact.negated and {fact.value, facet.value} == {"hot", "cold"} for fact in relevant
    ):
        return 1 if facet.negated else -1
    return 0


def facet_score(facets, facts, *, relational=True):
    states = [match(facet, facts, relational=relational) for facet in facets]
    return sum(states) / len(states) if states else 0.0, states


def flat_facts(recipe):
    """Explicit role-free ablation over exactly the same source vocabulary."""
    text = recipe.name + "\n" + method_text(recipe)
    result = [
        Fact(dim, value, "dish", "unbound", span, bool(NEGATION.search(text[:start])))
        for start, _, dim, value, span in mentions(text)
    ]
    return [*extract(recipe), *result]


def serialized(facts):
    return [asdict(fact) for fact in facts]
