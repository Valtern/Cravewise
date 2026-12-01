"""Whole original dish names, tied to the reviewed import revisions."""

import json
import logging
import re
import unicodedata
from functools import lru_cache

from app.core.config import BACKEND_DIR

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _titles():
    try:
        titles = json.loads((BACKEND_DIR / "app/data/source_titles.json").read_bytes())
        if not isinstance(titles, dict) or not all(
            isinstance(revisions, list)
            and revisions
            and all(
                isinstance(row, list)
                and len(row) == 2
                and row[0] in ("howtocook", "hansik")
                and isinstance(row[1], str)
                and re.fullmatch(r"[0-9a-f]{64}", row[1])
                for row in revisions
            )
            for revisions in titles.values()
        ):
            raise ValueError("Invalid source-title manifest")
        return titles
    except (OSError, ValueError):
        log.warning("Source-title manifest unavailable. Using ordinary ordering for title lookups.")
        return {}


def source_title_ids(query, candidates):
    name = unicodedata.normalize("NFC", query.strip())
    if not name or name.isascii():
        return set()
    revisions = _titles().get(name)
    if not revisions:
        return set()
    approved = {tuple(revision) for revision in revisions}
    return {
        recipe.id
        for recipe in candidates
        if (record := recipe.import_record) is not None
        and (record.source, record.content_hash) in approved
    }
