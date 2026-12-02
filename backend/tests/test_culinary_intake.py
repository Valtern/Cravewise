import csv
import io
from pathlib import Path

import pytest

from research.culinary_review_tool.freeze_intake import freeze_intake

TEMPLATE = Path(__file__).parents[1] / "research/culinary_review_tool/genuine-cravings-template.csv"


def test_intake_preserves_participant_clusters_and_separates_origin_records():
    with TEMPLATE.open(encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    with pytest.raises(ValueError, match="line 2"):
        freeze_intake(TEMPLATE.read_bytes(), set())
    for i, row in enumerate(rows):
        group = row["cohort_slot"]
        row.update(
            query_id=f"test-{i}",
            cluster_id=f"group-{i // 2}",
            independent_origin="private-reference",
            reuse_authorized="yes",
            language="zh" if group == "cjk_mixed" else "en",
            craving_text=f"fixture {i}",
            constraints_json='{"budget":"300","recipe_scope":"meals"}'
            if group == "constrained"
            else '{"budget":null,"recipe_scope":"all"}',
            slices={"constrained": "en;constrained", "cjk_mixed": "cjk", "english_everyday": "en"}[
                group
            ],
        )

    def encode():
        stream = io.StringIO()
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        return stream.getvalue().encode()

    frozen = freeze_intake(encode(), set())
    assert len(frozen["rows"]) == 100
    assert len({row["cluster"] for row in frozen["rows"]}) == 50
    assert "private-reference" not in str(frozen)
    assert frozen["rows"][-1]["constraints"]["budget"] == "300"
    with pytest.raises(ValueError, match="line 2"):
        freeze_intake(encode(), {"fixture 0"})
    rows[0]["reuse_authorized"] = "no"
    with pytest.raises(ValueError, match="line 2"):
        freeze_intake(encode(), set())
