"""Build the explicitly AI-assisted CraveWise everyday recipe bundle offline."""

import json
from pathlib import Path

from app.data.ingestion.mappings import CANONICAL
from app.data.ingestion.parsers import digest

HERE = Path(__file__).parent
DATA = HERE.parents[1] / "app/data"

# Quantities are authored for these preparations, not inferred from outside recipes.
RECIPES = json.loads((HERE / "recipes.json").read_text(encoding="utf-8"))


def build():
    records, quality = [], []
    for number, (name, category, ingredients, instructions) in enumerate(RECIPES, 1):
        external_id = f"everyday-{number:02}"
        rows, tags, uncertainty = [], set(), set()
        for food, quantity in ingredients:
            meta = CANONICAL[food]
            unit = meta["unit"]
            tags.update(meta.get("tags", []))
            uncertainty.update(meta.get("uncertain_restrictions", []))
            measure = f"{quantity} {unit} {food}"
            rows.append(
                {
                    "canonical": food,
                    "original": measure,
                    "source_measure": measure,
                    "quantity": str(quantity),
                    "unit": unit,
                    "is_optional": False,
                }
            )
        data = {
            "source": "manual",
            "external_id": external_id,
            "source_url": "https://github.com/Valtern/Cravewise",
            "fetched_at": "2026-12-02T00:00:00+00:00",
            "name": name,
            "instructions": instructions
            + "\n\nCraveWise project recipe, AI-assisted draft; not kitchen-tested.",
            "ingredients": rows,
            "issues": [],
            "original_source": {
                "attribution": "CraveWise project recipe, AI-assisted draft; not kitchen-tested.",
                "ingredients": rows,
                "instructions": instructions,
            },
            "preparation_note": (
                "Recipe quantities serve two. AI-assisted project draft; not kitchen-tested."
            ),
        }
        data["content_hash"] = digest(data)
        review = {
            "source": "manual",
            "external_id": external_id,
            "content_hash": data["content_hash"],
            "servings": 2,
            "prep_minutes": None,
            "tags": sorted(tags),
            "uncertain_restrictions": sorted(uncertainty),
            "restrictions_reviewed": True,
            "rights_reviewed": True,
            "rights_review_note": (
                "AI-assisted CraveWise project recipe; no external source claimed."
            ),
        }
        records.append({"data": data, "review": review})
        quality.append(
            {
                "source": "manual",
                "external_id": external_id,
                "name": name,
                "content_hash": data["content_hash"],
                "category": category,
                "reason": "Complete project-authored preparation; AI-assisted draft.",
            }
        )
    return {"policy": "everyday-project-recipes-v1", "recipes": records}, {
        "policy": "recipe-quality-v1",
        "decisions": quality,
    }


if __name__ == "__main__":
    bundle, quality = build()
    for name, data in [
        ("everyday_catalog.json", bundle),
        ("everyday_quality_reviews.json", quality),
    ]:
        (DATA / name).write_text(
            json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )
    print(f"Built {len(bundle['recipes'])} AI-assisted project recipes")
