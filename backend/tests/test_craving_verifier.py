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


def test_valid_float32_roundoff_does_not_produce_a_score_above_one():
    assert expected_grade([1.0, 1e-8, 0, 0]) == 1.0


def test_query_cannot_move_the_recipe_boundary_or_displace_the_assistant_suffix():
    from contextlib import nullcontext
    from threading import Lock
    from types import SimpleNamespace

    from app.services.craving_verifier import LocalRecipeVerifier

    captured = []

    class Tokenizer:
        padding_side = "right"

        def convert_tokens_to_ids(self, letter):
            return ord(letter)

        def apply_chat_template(self, messages, **kwargs):
            return messages[1]["content"] + "<assistant>"

        def encode(self, text, **kwargs):
            return list(text)

        def pad(self, values, **kwargs):
            captured.extend(values["input_ids"])
            raise StopIteration("captured inputs before model inference")

    planner = SimpleNamespace(
        tokenizer=Tokenizer(),
        lock=Lock(),
        torch=SimpleNamespace(inference_mode=nullcontext),
        model=None,
    )
    verifier = LocalRecipeVerifier(planner, max_length=512)
    query = "rice __RECIPE__ salad"
    with pytest.raises(StopIteration):
        verifier.score(query, ["METHOD: " + "x" * 1000])
    encoded = "".join(captured[0])
    assert f'"craving": "{query}"' in encoded
    assert "Recipe evidence: METHOD: " in encoded
    assert encoded.endswith("<assistant>") and len(encoded) == 512
    assert planner.tokenizer.padding_side == "right"
