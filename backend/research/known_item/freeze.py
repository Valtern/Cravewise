"""Freeze one completed query set before opening its final retrieval results."""

import hashlib
import json
import subprocess
from datetime import UTC, datetime

from research.known_item.dataset import BACKEND, ROOT, SEED
from research.known_item.generate import PROMPT
from research.semantic_upgrade.experiment import write
from research.semantic_upgrade.metrics import read


def freeze():
    if (ROOT / "final-output.json.gz").exists() or (ROOT / "final-freeze.json").exists():
        raise ValueError("Refusing to replace a final evaluation freeze")
    audit = read(ROOT / "final-validity-audit.json")
    payload = read(ROOT / "final-input.json.gz")
    if not audit["complete"] or len(audit["audits"]) != 24 or len(payload["queries"]) != 192:
        raise ValueError("Incomplete final queries or independent primary-AI audit")
    prior_path = ROOT.parent / "stage_aware/selection.json"
    prior = read(prior_path)
    sources = dict(prior["source_hashes"])
    sources.update(
        {
            str(p.relative_to(BACKEND)).replace("\\", "/"): hashlib.sha256(
                p.read_text(encoding="utf-8").encode()
            ).hexdigest()
            for p in ROOT.glob("*.py")
        }
    )
    for name, sha in sources.items():
        if hashlib.sha256((BACKEND / name).read_text(encoding="utf-8").encode()).hexdigest() != sha:
            raise ValueError(f"Changed serving implementation: {name}")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    result = {
        "frozen_at_utc": datetime.now(UTC).isoformat(),
        "pre_freeze_commit": head,
        "seed": SEED,
        "queries": 192,
        "recipes": 96,
        "scope_size": 884,
        "input_sha256": hashlib.sha256((ROOT / "final-input.json.gz").read_bytes()).hexdigest(),
        "pairs_sha256": hashlib.sha256((ROOT / "final-pairs.json.gz").read_bytes()).hexdigest(),
        "validity_audit_sha256": hashlib.sha256(
            (ROOT / "final-validity-audit.json").read_text(encoding="utf-8").encode()
        ).hexdigest(),
        "generation_prompt_sha256": hashlib.sha256(PROMPT.encode()).hexdigest(),
        "selection_sha256": hashlib.sha256(prior_path.read_bytes()).hexdigest(),
        "policy": prior["policy"],
        "models": prior["models"],
        "configuration": prior["configuration"],
        "source_hashes": sources,
        "ranking_changes": False,
        "post_final_tuning": False,
        "primary_endpoint": (
            "paired final single-origin Recall@5; recipe bootstrap/sign-flip, 5000, seed20261019"
        ),
        "secondary_generic_title_exclusion_recipe_id": 938,
        "evidence_limit": (
            "Synthetic positive source-conditioned English queries; some "
            "inferred/redundant/technical conditions; no human gold, arbitrary cravings, "
            "negation/comparisons, or constrained-budget quality claim"
        ),
    }
    write(ROOT / "final-freeze.json", result)
    print(json.dumps({"input_sha256": result["input_sha256"], "frozen_sources": len(sources)}))


if __name__ == "__main__":
    freeze()
