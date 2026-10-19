"""Offline layout of reviewed publisher actions; never infer sentence boundaries."""

import re

from research.asian_catalog.acquire_china import action_blocks

MAIN_MARKER = re.compile(r"^(?:\d+[.)]|[-*+])\s+")
IMAGE = re.compile(r"!\[[^\]]*\]\([^\n)]*\)")
EMPTY_MARKER = re.compile(r"(?m)^[ \t]*(?:\d+[.)]|[-*+])[ \t]*$")
NESTED_NUMBER = re.compile(r"(?m)^([ \t]+)\d+[.)]\s+")


def without_images(text: str) -> str:
    """Omit presentation assets while keeping adjacent words and source links."""
    return EMPTY_MARKER.sub("", IMAGE.sub("", text)).strip()


def hansik_method(sections: list[dict]) -> str:
    """Number each authored list item across preparation/cooking sections."""
    blocks, number = [], 0
    for section in sections:
        heading = section["heading"].strip()
        items = [item.strip() for item in section["items"] if item.strip()]
        if not items:
            continue
        if heading.upper().rstrip(":") in {"TIP", "TIPS", "NOTE", "NOTES"}:
            blocks.extend(["Notes:", *["- " + item for item in items]])
            continue
        if heading:
            blocks.append("## " + heading)
        for item in items:
            number += 1
            blocks.append(f"{number}. {MAIN_MARKER.sub('', item, count=1)}")
    if not number:
        raise ValueError("Source method has no cooking action")
    return "\n\n".join(blocks)


def howtocook_method(groups: list[dict], notes: str = "") -> str:
    """Renumber source main lists, preserving nested actions and group order."""
    blocks, number = [], 0
    for group in groups:
        markdown = without_images(group["markdown_en"])
        if not markdown:
            continue
        if group["heading_en"]:
            blocks.append("## " + group["heading_en"].strip())
        for action in action_blocks(markdown):
            number += 1
            body = MAIN_MARKER.sub("", action, count=1)
            # A source's indented ordered sublist is supporting action layout.
            # Only its marker changes; temperatures, times and clauses remain.
            body = NESTED_NUMBER.sub(r"\1- ", body)
            blocks.append(f"{number}. {body}")
    if not number:
        raise ValueError("Source method has no cooking action")
    notes = without_images(notes)
    if notes:
        blocks.extend(["Notes:", notes])
    return "\n\n".join(blocks)
