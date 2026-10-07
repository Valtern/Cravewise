"""Offline Decimal pricing primitives. No HTTP, training or customer-time inference."""

from decimal import Decimal, localcontext
from statistics import median

POLICY = "price-model-v2.1"


def positive(value: str | Decimal) -> Decimal:
    amount = Decimal(value)
    if not amount.is_finite() or amount <= 0 or amount >= Decimal("1000000000"):
        raise ValueError("Model operands must be finite, positive and bounded")
    return amount


def inflation(price: str, old_index: str, new_index: str) -> Decimal:
    with localcontext() as context:
        context.prec = 50
        return positive(price) * positive(new_index) / positive(old_index)


def relative_ratio(pairs: list[dict]) -> Decimal:
    """Median of synchronized, same-currency/unit/form market comparisons."""
    if not pairs:
        raise ValueError("No comparable market pairs")
    keys = set()
    with localcontext() as context:
        context.prec = 50
        ratios = []
        for row in pairs:
            key = (row["market"], row["period"])
            if key in keys or row["target_unit"] != row["anchor_unit"]:
                raise ValueError("Duplicate or incompatible market pair")
            keys.add(key)
            ratios.append(positive(row["target_price"]) / positive(row["anchor_price"]))
        return median(ratios)


def yield_bound(price: str, fraction: str) -> Decimal:
    """Acquisition-equivalent portion bound; no credit for discarded co-products."""
    factor = positive(fraction)
    if factor > 1:
        raise ValueError("Edible yield cannot exceed one")
    with localcontext() as context:
        context.prec = 50
        return positive(price) / factor


def category_estimate(anchors: list[Decimal], safety: str = "1.15") -> Decimal:
    """Same-dimensional reviewed family donors, upper median plus explicit margin."""
    if not anchors:
        raise ValueError("Unseen family has no grounded donors; retain legacy fallback")
    with localcontext() as context:
        context.prec = 50
        return sorted(positive(a) for a in anchors)[len(anchors) // 2] * positive(safety)


def reference_cents(value: Decimal) -> Decimal:
    """Ceil exactly once at the database's two-decimal reference boundary."""
    with localcontext() as context:
        context.prec = 50
        cents, remainder = divmod(positive(value) * 100, Decimal(1))
        return (cents + bool(remainder)) / 100
