"""Measure candidate access and replay each stage of the historical 192-item CUDA run."""

from research.cpu_distillation.data import read, write
from research.mobile_context.trial import HEAD, HERE, ROOT


def historical():
    frozen = read(ROOT / "known_item/final-output.json.gz")["results"]
    mobile = read(ROOT / "mobile_search/phone-orders.json.gz")
    counts = {}
    for row in frozen:
        origin = row["recipe_id"]
        q = row["id"]
        expanded = row["head"]
        coarse = sorted(
            zip(expanded, row["condition_scores"][0], strict=True), key=lambda p: -round(p[1], 6)
        )
        assert [i for i, _ in coarse[:20]] == row["verifier_head"]
        orders = {
            "minilm_top5": row["baseline"][:5],
            "embedding_top5": mobile[q][:5],
            "embedding_top8": mobile[q][:HEAD],
            "historical_expanded_top80": expanded,
            "historical_reranked_top5": [i for i, _ in coarse[:5]],
            "historical_reranked_top20": row["verifier_head"],
            "historical_verified_top5": row["verified_full"][:5],
        }
        for stage, ids in orders.items():
            counts[stage] = counts.get(stage, 0) + int(origin in ids)
    assert len(frozen) == 192
    return {"cohort": "source-generated known item", "n": len(frozen), "origin_found": counts}


if __name__ == "__main__":
    write(HERE / "historical-headroom.json", historical())
