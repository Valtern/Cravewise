"""Freshness and conservative cost policy for database-only recommendations."""

from decimal import Decimal, localcontext

STALE_DAYS = 30
LINE_ROUNDING_POLICY = "whole-twd-line-ceiling-v1"


def purchase_cost(
    quantity: Decimal, reference_price: Decimal, reference_quantity: Decimal
) -> tuple[Decimal, Decimal]:
    """Return unrounded Decimal evidence and the exact whole-TWD ceiling.

    Fifty digits exceed the precision needed by the catalog's Numeric(12, *)
    operands. Quotient/remainder decides the ceiling before a recurring division
    is approximated. Original operands remain in recommendation provenance.
    """
    if (
        not all(v.is_finite() for v in (quantity, reference_price, reference_quantity))
        or quantity <= 0
        or reference_price < 0
        or reference_quantity <= 0
    ):
        raise ValueError(
            "Purchase operands must be finite and nonnegative with positive quantities"
        )
    with localcontext() as context:
        context.prec = 50
        numerator = quantity * reference_price
        whole, remainder = divmod(numerator, reference_quantity)
        conservative = whole + (1 if remainder else 0)
        return numerator / reference_quantity, conservative
