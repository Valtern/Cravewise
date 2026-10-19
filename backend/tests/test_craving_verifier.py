import math

import pytest

from app.services.craving_verifier import expected_grade


def test_verifier_score_preserves_the_declared_order_of_compatibility_classes():
    assert expected_grade([1, 0, 0, 0]) > expected_grade([0, 1, 0, 0])
    assert expected_grade([0, 1, 0, 0]) > expected_grade([0, 0, 1, 0])
    assert expected_grade([0, 0, 1, 0]) > expected_grade([0, 0, 0, 1])


@pytest.mark.parametrize("values", [[math.nan, 0, 0, 0], [0.8, 0.8, 0, 0], [1, 0], [2, -1, 0, 0]])
def test_invalid_class_probabilities_are_rejected(values):
    with pytest.raises(ValueError):
        expected_grade(values)
