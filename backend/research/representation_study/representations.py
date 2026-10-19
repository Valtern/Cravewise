"""Query-independent, source-grounded MiniLM preprocessing experiments."""

import re

import numpy as np

from research.semantic_upgrade.legacy import recipe_text

METHOD_END = re.compile(
    r"(?m)^\s*(?:Adapted from Wikibooks contributors:|Source:|Source publication:|License:)"
)
# Culinary vocabulary is fixed before evaluation. Select source clauses, not
# inferred labels: e.g. frying never manufactures a 'crispy' texture claim.
CULINARY = re.compile(
    r"\b(?:crisp\w*|crunch\w*|cream\w*|smooth|silky|tender|chewy|sticky|fluffy|"
    r"spicy|sweet|sour|tangy|savory|savoury|smok\w*|bitter|umami|mild|rich|"
    r"chill\w*|cold|cool\w*|hot|warm|refresh\w*|golden|browne?d?|"
    r"fry|fried|frying|stir.fry|steam\w*|simmer\w*|boil\w*|roast\w*|"
    r"bake\w*|baking|grill\w*|brais\w*|poach\w*|blend\w*|puree\w*|"
    r"broth|soup|sauce|marinat\w*|ferment\w*|serve\w*)\b",
    re.I,
)


def method_text(recipe):
    return METHOD_END.split(recipe.instructions, maxsplit=1)[0].strip()


def source_names(recipe):
    data = recipe.import_record.data if recipe.import_record else {}
    names = []
    for row in data.get("ingredients", []):
        public = row.get("literal_source_evidence", {}).get("public_form_evidence", {})
        english = public.get("publisher_english_ingredient_same_native_index", {})
        original = english.get("name") or row.get("original", "")
        # Native-only expressions cannot be reliably embedded by English MiniLM.
        # Keep their reviewed canonical identity instead of inventing translation.
        if re.search(r"[\u3000-\u9fff\uac00-\ud7af]", original):
            original = row.get("canonical", "")
        original = re.sub(r"\[\[[^]|]+\|([^]]+)\]\]", r"\1", original)
        original = re.sub(r"\[\[([^]]+)\]\]", r"\1", original)
        original = re.sub(
            r"^[\s*~\d\u00bc-\u00be\u2150-\u215e/.,()-]+"
            r"(?:(?:g|kg|ml|l|oz|lb|cups?|tablespoons?|teaspoons?|tbsp|tsp)\b\s*)?",
            "",
            original,
            flags=re.I,
        )
        original = " ".join(original.split()).strip(" ,.;")
        if original:
            names.append(original)
    return list(dict.fromkeys(names))


def compact_text(recipe, *, source_forms=False):
    canonical = sorted({line.ingredient.normalized_name for line in recipe.ingredients})
    data = recipe.import_record.data if recipe.import_record else {}
    cuisines = data.get("semantic_metadata", {}).get("cuisines", [])
    cuisine = f" Cuisine: {', '.join(cuisines)}." if cuisines else ""
    clauses = re.split(r"(?<=[.!?;])\s+|\n+", method_text(recipe))
    selected = [clause.strip() for clause in clauses if CULINARY.search(clause)]
    # Bound verbatim clauses; favor shorter source statements so a single long
    # action cannot consume the entire encoder window. Preserve deterministic ties.
    selected = sorted(enumerate(selected), key=lambda item: (len(item[1]), item[0]))
    evidence = " ".join(clause for _, clause in selected)[:1300]
    forms = f" Source ingredients: {', '.join(source_names(recipe))}." if source_forms else ""
    return (
        f"{recipe.name}.{cuisine} Ingredients: {', '.join(canonical)}."
        f"{forms} Culinary preparation: {evidence}"
    )[:6000]


def normalize(matrix):
    matrix = np.asarray(matrix, dtype=np.float32)
    return matrix / np.linalg.norm(matrix, axis=-1, keepdims=True).clip(min=1e-9)


def fit_all_but_top(documents):
    """One unsupervised component, fitted to documents only (never queries)."""
    documents = np.asarray(documents, dtype=np.float32)
    mean = documents.mean(axis=0)
    centered = documents - mean
    _, singular, axes = np.linalg.svd(centered, full_matrices=False)
    return mean, axes[0], singular**2 / (singular**2).sum()


def transform(matrix, mean, axis):
    centered = np.asarray(matrix, dtype=np.float32) - mean
    return normalize(centered - np.outer(centered @ axis, axis))


def views(recipe):
    return {
        "baseline": recipe_text(recipe),
        "compact": compact_text(recipe),
        "source_forms": compact_text(recipe, source_forms=True),
    }
