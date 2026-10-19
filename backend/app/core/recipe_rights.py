"""Public credit retained with reviewed cookbook text, independently of UI support."""

ATTRIBUTED_SOURCES = frozenset(
    {"wikibooks", "usda", "nhlbi", "basedcooking", "maff", "hansik", "howtocook"}
)


def recipe_credit(data: dict) -> dict:
    license_ = data.get("license") or {}
    rights = license_.get("site_rights", {})
    extra = license_.get("additional_attribution", [])
    return {
        "license_name": rights.get("text")
        or license_.get("name")
        or license_.get("license_name", ""),
        "license_url": rights.get("url") or license_.get("url") or license_.get("license_url", ""),
        "credit": license_.get("attribution", "Wikibooks contributors"),
        "additional_credit": "\n".join(item["credit"] for item in extra),
        "additional_source_url": extra[0]["url"] if extra else None,
        "changes": license_.get(
            "changes", "Ingredient quantities and names normalized for CraveWise."
        ),
    }
