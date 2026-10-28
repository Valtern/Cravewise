"""Contextual source windows, without inferred culinary facts or eligibility rules."""

import hashlib
import re

REPRESENTATION = "ordered-source-context-v2"
MAX_SOURCE_CHARS = 40000


def source_text(recipe):
    ingredients = []
    # SQL relationship iteration has no ordering guarantee. Canonical names are
    # unique per recipe and stable across both database and snapshot orderings.
    for line in sorted(
        recipe.ingredients,
        key=lambda item: item.ingredient.normalized_name,
    ):
        name = line.ingredient.normalized_name
        amount = line.source_measure
        if not amount:
            amount = (
                f"{line.quantity} {line.unit}"
                if line.quantity is not None
                else "amount unspecified"
            )
        ingredients.append(f"{'Optional: ' if line.is_optional else ''}{name} ({amount})")
    method = re.split(
        r"(?m)^\s*(?:Adapted from Wikibooks contributors:|Source:|Source publication:|License:)",
        recipe.instructions,
        maxsplit=1,
    )[0].strip()
    return f"{recipe.name}.\nIngredients: {'; '.join(ingredients)}.\nPreparation:\n{method}"


def fingerprint(text):
    return hashlib.sha256((REPRESENTATION + "\n" + text).encode()).hexdigest()


def spans(text, tokenizer):
    """Overlapping original-source intervals with neighboring operation context.

    Prefer complete sentence/step boundaries near token-window edges. Original
    text, ingredient optionality and order are retained; no action-patient graph
    is guessed. All windows are prepared offline, never during customer search.
    """
    if not text or len(text) > MAX_SOURCE_CHARS:
        raise ValueError("Unsupported source length")
    offsets = [(a, b) for a, b in tokenizer.encode(text).offsets if b > a]
    if not offsets:
        raise ValueError("Empty source tokens")
    boundaries = sorted(
        {
            0,
            len(text),
            *(
                m.end()
                for m in re.finditer(r"\n\s*\n|(?<=[.!?])\s+(?=[A-Z])|\n(?=\s*\d+[.)] )", text)
            ),
        }
    )
    windows = []
    for start in range(0, len(offsets), 80):
        a, b = offsets[start][0], offsets[min(start + 127, len(offsets) - 1)][1]
        earlier = [x for x in boundaries if max(0, a - 120) <= x <= a]
        later = [x for x in boundaries if b <= x <= min(len(text), b + 120)]
        a, b = (earlier[-1] if earlier else a), (later[0] if later else b)
        if (a, b) not in windows:
            windows.append((a, b))
        if b == len(text):
            break
    overview = min(text.index("\nPreparation:"), offsets[min(63, len(offsets) - 1)][1])
    ending = (offsets[max(0, len(offsets) - 96)][0], len(text))
    return {"windows": windows, "overview_end": overview, "ending": ending, "tokens": len(offsets)}


def context(record, best):
    text = record["text"]
    if record["tokens"] <= 300:
        return text
    ranges = sorted(
        [(0, record["overview_end"]), tuple(record["windows"][best][:2]), tuple(record["ending"])]
    )
    merged = []
    for a, b in ranges:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    # Position markers disclose omitted gaps; "end" is not a claim about the
    # serving state. Later instructions remain visible beside a matching step.
    return "\n[intervening source omitted]\n".join(
        f"Source characters {a}-{b}: {text[a:b]}" for a, b in merged
    )


def hypothesis(query):
    body = re.sub(
        r"^(?:(?:i(?:'d| would)?\s+)?(?:want|would like|like)|i am craving|i'm craving)\s+",
        "",
        query.strip(),
        flags=re.I,
    )
    return f"The dish is {body.rstrip('.!?')}."
