"""Source-shaped instruction fixtures; no acquisition or model calls."""

import pytest

from research.asian_catalog.format_methods import hansik_method, howtocook_method


def test_hansik_numbers_source_actions_across_sections_and_preserves_tip():
    assert hansik_method(
        [
            {"heading": "PREPARATION", "items": ["Wash rice. Soak for 30 minutes, then drain."]},
            {"heading": "COOKING", "items": ["Add 1½ cups water.", "Simmer for 25 minutes."]},
            {"heading": "TIP", "items": ["Use less water for glutinous rice."]},
        ]
    ) == (
        "## PREPARATION\n\n1. Wash rice. Soak for 30 minutes, then drain.\n\n"
        "## COOKING\n\n2. Add 1½ cups water.\n\n3. Simmer for 25 minutes.\n\n"
        "Notes:\n\n- Use less water for glutinous rice."
    )


def test_hansik_does_not_consume_a_leading_measure_or_split_sentences():
    assert hansik_method(
        [{"heading": "COOKING", "items": ["1 cup water is needed. Bring it to a boil."]}]
    ) == ("## COOKING\n\n1. 1 cup water is needed. Bring it to a boil.")


def test_howtocook_keeps_substeps_and_renumbers_across_authored_groups():
    assert howtocook_method(
        [
            {
                "heading_en": "Preparation",
                "markdown_en": (
                    "1. Heat the pan.\n  - Add 3ml oil.\n  - Pour that oil out.\n2. Add fresh oil."
                ),
            },
            {
                "heading_en": "Cooking",
                "markdown_en": (
                    "1. Cook at 180°C for 20–25 minutes.\n  1. Check the centre.\n2. Serve."
                ),
            },
        ],
        "Do not add more water midway.",
    ) == (
        "## Preparation\n\n1. Heat the pan.\n  - Add 3ml oil.\n  - Pour that oil out.\n\n"
        "2. Add fresh oil.\n\n## Cooking\n\n3. Cook at 180°C for 20–25 minutes.\n"
        "  - Check the centre.\n\n4. Serve.\n\nNotes:\n\nDo not add more water midway."
    )


def test_howtocook_omits_images_without_omitting_neighboring_method_words():
    assert howtocook_method(
        [
            {
                "heading_en": None,
                "markdown_en": (
                    "1. Mix.\n2. ![Photo](./photo.jpg)\n3. Serve.\n"
                    "  - See ![photo](./other.jpg) after cooling."
                ),
            }
        ],
        "Reference: [source video](https://example.org/video).",
    ) == (
        "1. Mix.\n\n2. Serve.\n  - See  after cooling.\n\nNotes:\n\n"
        "Reference: [source video](https://example.org/video)."
    )


def test_unmarked_source_paragraph_remains_one_main_action():
    assert (
        howtocook_method(
            [
                {
                    "heading_en": None,
                    "markdown_en": "Combine gently. Rest for 15 minutes. Serve warm.",
                }
            ],
            "",
        )
        == "1. Combine gently. Rest for 15 minutes. Serve warm."
    )


@pytest.mark.parametrize("formatter,value", [(hansik_method, []), (howtocook_method, [])])
def test_empty_methods_are_rejected_instead_of_creating_a_recipe(formatter, value):
    with pytest.raises(ValueError, match="cooking action"):
        formatter(value)
