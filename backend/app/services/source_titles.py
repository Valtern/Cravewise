"""Whole original dish names, tied to the reviewed import revisions."""

import json
import unicodedata
from functools import lru_cache

from app.core.config import BACKEND_DIR


@lru_cache(maxsize=1)
def _titles():
    return json.loads((BACKEND_DIR / "app/data/source_titles.json").read_bytes())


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
