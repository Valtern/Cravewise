"""Read-only public-catalog checks and an offline ingredient presentation preview."""

import hashlib
import html
import json
import re
from pathlib import Path

from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_from_candidates
from research.human_feedback.presentation import present_line
from research.human_study.engine import CATALOG
from research.phase1.snapshot import candidates, load

HERE = Path(__file__).parent
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def build(output=HERE):
    snapshot, digest = load(CATALOG)
    recipes = candidates(snapshot)
    lines = [
        {
            "recipe_id": recipe.id,
            "recipe": recipe.name,
            "name": line.ingredient.normalized_name,
            "quantity": str(line.quantity) if line.quantity is not None else None,
            "unit": line.unit,
            "source_measure": line.source_measure,
            "optional": line.is_optional,
        }
        for recipe in recipes
        for line in recipe.ingredients
    ]
    native = [line for line in lines if CJK.search(line["source_measure"] or "")]
    breakfast = recommend_from_candidates(
        recipes,
        MealSearchConstraints(budget=None, recipe_scope="breakfast").model_copy(
            update={"limit": len(recipes)}
        ),
    )
    names = {recipe.id: recipe.name for recipe in recipes}
    noodle = re.compile(r"\b(?:noodles?|pasta|spaghetti|somen|udon|ramen|soba)\b", re.I)
    report = {
        "snapshot_sha256": digest,
        "recipes": len(recipes),
        "canonical_names_with_cjk": len(
            {line["name"] for line in lines if CJK.search(line["name"])}
        ),
        "source_measure_lines_with_cjk": len(native),
        "recipes_with_cjk_source_measure": len({line["recipe_id"] for line in native}),
        "cjk_lines_with_supported_catalog_amount": sum(
            present_line(line)["catalog_amount"] is not None for line in native
        ),
        "cjk_lines_needing_original_measure": sum(
            present_line(line)["catalog_amount"] is None for line in native
        ),
        "breakfast_feasible": breakfast.total_feasible,
        "breakfast_noodle_title_matches": sum(
            bool(noodle.search(names[row.id])) for row in breakfast.recommendations
        ),
        "interpretation": (
            "Title keyword diagnostic is not an exhaustive culinary coverage judgment; "
            "Phase 1 scope is authoritative."
        ),
    }
    chosen = sorted(
        native,
        key=lambda line: hashlib.sha256(json.dumps(line, sort_keys=True).encode()).hexdigest(),
    )[:12]
    rows = [{"recipe": line["recipe"], **present_line(line)} for line in chosen]
    table = "".join(
        "<tr><td>"
        + html.escape(row["recipe"])
        + "</td><td><strong>"
        + html.escape(row["display_name"])
        + "</strong></td><td>"
        + html.escape(row["catalog_amount"] or row["amount_notice"])
        + "</td><td><details><summary>Original source text</summary><p>"
        + html.escape(row["original_measure"] or "")
        + "</p></details></td></tr>"
        for row in rows
    )
    page = (
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Offline ingredient presentation preview</title><style>
body{font:17px system-ui;max-width:1100px;margin:30px auto;padding:0 18px;color:#19251c}
table{border-collapse:collapse;width:100%}
td,th{padding:14px;border:1px solid #ccc;text-align:left;vertical-align:top}
p{white-space:pre-wrap;overflow-wrap:anywhere}h1{font-size:26px}
@media(max-width:650px){table,thead,tbody,tr,td,th{display:block}thead{display:none}
tr{margin:20px 0}td{border-top:0}td:first-child{border-top:1px solid #ccc}}
</style><h1>Ingredient identity first</h1>
<p>Offline prototype using public frozen source lines. Catalog amounts reuse existing
normalized data. Unknown amounts remain unknown. Original source text is preserved
without translation. This has not changed the live study or application.</p>
<table><thead><tr><th>Recipe</th><th>Ingredient</th><th>Catalog amount</th><th>Source</th>
</tr></thead><tbody>"""
        + table
        + "</tbody></table></html>"
    )
    (output / "ingredient-preview.html").write_text(page, encoding="utf-8")
    (output / "catalog-diagnostics.json").write_text(json.dumps(report, indent=2) + "\n")
    (output / "ingredient-preview.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


if __name__ == "__main__":
    print(json.dumps(build()))
