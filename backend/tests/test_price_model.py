from decimal import Decimal, localcontext

import pytest

from app.data.price_model import (
    category_estimate,
    inflation,
    reference_cents,
    relative_ratio,
    yield_bound,
)


def test_exact_model_arithmetic_and_single_reference_ceiling():
    assert inflation("75", "100", "112.50") == Decimal("84.375")
    assert reference_cents(inflation("75", "100", "112.50")) == Decimal("84.38")
    with localcontext() as context:
        context.prec = 50
        assert yield_bound("8.46", ".89") == Decimal("8.46") / Decimal(".89")
    assert category_estimate([Decimal(4), Decimal(6)]) == Decimal("6.90")


def test_ratios_use_comparable_pairs_and_robust_median():
    pairs = [
        dict(
            market="US",
            period=str(i),
            target_unit="lb",
            anchor_unit="lb",
            target_price=str(p),
            anchor_price="2",
        )
        for i, p in enumerate([4, 6, 200])
    ]
    assert relative_ratio(pairs) == Decimal(3)
    with pytest.raises(ValueError, match="Duplicate"):
        relative_ratio(pairs + [pairs[0]])
    pairs[0]["target_unit"] = "kg"
    with pytest.raises(ValueError, match="incompatible"):
        relative_ratio(pairs)


@pytest.mark.parametrize("bad", ["0", "-1", "NaN", "Infinity", "1000000000"])
def test_invalid_data_cannot_become_an_estimate(bad):
    with pytest.raises(ValueError):
        inflation("10", bad, "100")
    with pytest.raises(ValueError):
        category_estimate([Decimal(bad)])


def test_unknown_family_and_invalid_yield_fail_to_legacy():
    with pytest.raises(ValueError, match="legacy"):
        category_estimate([])
    with pytest.raises(ValueError):
        yield_bound("10", "1.01")
    with pytest.raises(ValueError):
        relative_ratio([])
