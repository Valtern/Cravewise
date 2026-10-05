"""Conservative units and dates; no densities or guessed package sizes."""

import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from app.core.ingredients import normalize_name
from app.data.ingestion.mappings import MEAL_ALIASES

FACTORS = {
    "g": ("g", Decimal("1")),
    "gram": ("g", Decimal("1")),
    "grams": ("g", Decimal("1")),
    "kg": ("g", Decimal("1000")),
    "oz": ("g", Decimal("28.349523125")),
    "ounce": ("g", Decimal("28.349523125")),
    "ounces": ("g", Decimal("28.349523125")),
    "lb": ("g", Decimal("453.59237")),
    "lbs": ("g", Decimal("453.59237")),
    "ml": ("ml", Decimal("1")),
    "l": ("ml", Decimal("1000")),
    "litre": ("ml", Decimal("1000")),
    "litres": ("ml", Decimal("1000")),
    "liter": ("ml", Decimal("1000")),
    "liters": ("ml", Decimal("1000")),
    # Unqualified spoons/fl oz vary by region; only explicit standards qualify.
    "metric tsp": ("ml", Decimal("5")),
    "metric tbsp": ("ml", Decimal("15")),
    "us fl oz": ("ml", Decimal("29.5735295625")),
    "imperial fl oz": ("ml", Decimal("28.4130625")),
    "piece": ("piece", Decimal("1")),
    "pieces": ("piece", Decimal("1")),
}
NUMBER = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"


def decimal_amount(value: object) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("Prices/quantities must be decimal, not binary float")
    try:
        result = Decimal(str(value).strip())
    except InvalidOperation as error:
        raise ValueError("Invalid decimal") from error
    if not result.is_finite() or result <= 0:
        raise ValueError("Missing, nonpositive or nonfinite value")
    return result


def fraction(value: str) -> Decimal:
    if "/" not in value:
        return decimal_amount(value)
    whole, _, part = value.rpartition(" ")
    numerator, denominator = (int(item) for item in part.split("/"))
    if denominator <= 0:
        raise ValueError("Invalid fraction")
    reduced = Fraction(numerator, denominator)
    remainder = reduced.denominator
    for factor in (2, 5):
        while remainder % factor == 0:
            remainder //= factor
    if remainder != 1:
        raise ValueError("Nonterminating fraction")
    result = Decimal(reduced.numerator) / Decimal(reduced.denominator)
    return (Decimal(whole) if whole else Decimal(0)) + result


def normalize_measure(measure: str, canonical: str | None) -> tuple[Decimal, str]:
    if len(measure) > 100:
        raise ValueError("Measure exceeds parser bound")
    text = normalize_name(measure)
    match = re.fullmatch(rf"({NUMBER})\s*([a-z ]*)", text)
    if not match:
        raise ValueError("Unsupported measure")
    quantity = fraction(match[1])
    unit = match[2].strip()
    if canonical == "egg" and unit in {"", "egg", "eggs"} and quantity % 1 == 0:
        unit = "piece"
    if unit not in FACTORS:
        raise ValueError("Unsupported or ambiguous unit")
    normalized_unit, factor = FACTORS[unit]
    amount = quantity * factor
    if amount <= 0 or amount >= Decimal("1000000000"):
        raise ValueError("Quantity out of range")
    return amount, normalized_unit


def ingredient_alias(original: str) -> str | None:
    return MEAL_ALIASES.get(normalize_name(original))


def observation_date(value: object) -> datetime:
    text = str(value).strip()
    match = re.fullmatch(r"(\d{3,4})[./-](\d{1,2})[./-](\d{1,2})", text)
    if not match:
        raise ValueError("Unsupported observation date")
    year, month, day = map(int, match.groups())
    if year < 1911:
        year += 1911  # Documented ROC calendar; store date at UTC midnight, not fetch time.
    return datetime(year, month, day, tzinfo=UTC)
