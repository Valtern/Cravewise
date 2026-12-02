"""Source-bound serving corrections and current restriction notices."""

import re

NOTICE = "Ingredient composition varies; this recipe is withheld for declared "
LEGACY_NOTICE = re.compile(r"(\r?\n)" + re.escape(NOTICE) + r"[a-z]+(?:, [a-z]+)* restrictions\.\Z")


def safety_review(recipe):
    row = recipe.import_record
    review = row.operational_data.get("phase1_safety") if row else None
    if isinstance(review, dict) and review.get("content_hash") == row.content_hash:
        return review
    return {}


def uncertain_restrictions(recipe):
    row = recipe.import_record
    curation = (row.operational_data.get("curation") or {}) if row else {}
    return set(curation.get("uncertain_restrictions", [])) | set(
        safety_review(recipe).get("uncertain_restrictions", [])
    )


def serving_instructions(recipe, review):
    instructions = recipe.instructions
    if replacement := review.get("method_replacement"):
        instructions = instructions.replace(*replacement, 1)
    notice = LEGACY_NOTICE.search(instructions)
    row = recipe.import_record
    curation = row.operational_data.get("curation") if row else None
    if not curation or not (notice or review.get("uncertain_restrictions")):
        return instructions
    newline = notice[1] if notice else "\n\n"
    if notice:
        instructions = instructions[: notice.start()]
    holds = sorted(uncertain_restrictions(recipe))
    return instructions + (newline + NOTICE + ", ".join(holds) + " restrictions." if holds else "")
