"""Offline identity-first ingredient preview; never changes source or serving data."""

from decimal import Decimal, InvalidOperation

from app.core.ingredient_presentation import ingredient_presentation

POLICY = "offline-identity-first-ingredients-v1"


def present_line(line):
    name = line["name"]
    amount = None
    try:
        value = Decimal(str(line.get("quantity")))
        if value.is_finite() and value >= 0 and line.get("unit") in {"g", "ml", "piece"}:
            amount = f"{value.normalize():f} {line['unit']}"
    except InvalidOperation:
        pass
    return {
        "canonical_name": name,
        "display_name": ingredient_presentation(name)["display_name"],
        "catalog_amount": amount,
        "amount_notice": "Catalog amount" if amount else "See original measure",
        "original_measure": line.get("source_measure"),
        "optional": bool(line.get("optional", False)),
    }
