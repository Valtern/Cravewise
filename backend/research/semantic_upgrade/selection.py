"""Require a hash-bound development decision before reading held-out queries."""

import hashlib
import json
import re
import sys
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).parent
APP = ROOT.parents[1] / "app"
SYSTEMS = {
    "minilm_current",
    "minilm_v1_raw",
    "minilm_multiview",
    "minilm_evidence_v2",
    "bm25",
    "minilm_rrf",
    "e5_dense",
    "e5_evidence_v1",
    "e5_rrf",
    "minilm_rrf_cross20",
    "e5_rrf_cross20",
    "bge_evidence_v1",
    "bge_dense",
    "bge_rrf",
}


def text_sha(path: Path) -> str:
    return hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()


def configuration_hashes(model_root: Path) -> dict:
    return {
        "runtime": {
            "python": sys.version,
            **{
                name: version(name)
                for name in ("numpy", "onnxruntime", "tokenizers", "sqlalchemy", "pydantic")
            },
        },
        "code": {
            name: text_sha(ROOT / name)
            for name in ("experiment.py", "legacy.py", "ranking.py", "models.py", "selection.py")
        },
        "query_manifest": text_sha(ROOT / "query-manifest.json"),
        "application_code": {
            path.relative_to(APP).as_posix(): text_sha(path)
            for path in sorted(APP.rglob("*.py"))
        },
        "catalog_metadata": {
            path.relative_to(APP / "data").as_posix(): text_sha(path)
            for path in sorted((APP / "data").rglob("*.json"))
        },
        "snapshot_hydrator": text_sha(ROOT.parent / "phase1" / "snapshot.py"),
        "legacy_vectors": hashlib.sha256(
            (ROOT / "legacy_vectors.json.gz").read_bytes()
        ).hexdigest(),
        "model_manifests": {
            name: text_sha(model_root / name / "manifest.json")
            for name in ("minilm_v1", "multilingual_e5", "cross_encoder", "bge_small_en")
        },
    }


def validate_selection(path: Path | None, snapshot_hash: str, model_root: Path) -> dict:
    if path is None or not path.is_file():
        raise ValueError("Freeze the development-selected configuration before held-out evaluation")
    decision = json.loads(path.read_text(encoding="utf-8"))
    if (
        decision.get("policy") != "semantic-selection-v1"
        or decision.get("chosen_system") not in SYSTEMS
        or decision.get("tuning_complete") is not True
        or decision.get("snapshot_sha256") != snapshot_hash
        or decision.get("configuration_hashes") != configuration_hashes(model_root)
        or any(
            not re.fullmatch(r"[0-9a-f]{64}", decision.get(key, ""))
            for key in ("development_judgments_sha256", "development_pool_sha256")
        )
    ):
        raise ValueError(
            "Held-out evaluation requires an unchanged, hash-bound development selection"
        )
    return decision
