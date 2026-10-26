"""Explicit offline Colab stages. All paths refer to an allowlisted public bundle."""

import gc
import os
import sys
import time
import zipfile
from pathlib import Path

from research.cpu_distillation.data import digest, read, write

ROOT = Path("/content/cravewise-distillation")
PUBLIC = ROOT / "public"


def provision():
    from huggingface_hub import hf_hub_download

    from research.cpu_distillation import teacher
    from research.cpu_distillation.models import MODEL_ID, REVISION

    teacher.provision(ROOT / "teacher-models")
    for name in [
        "config.json",
        "model.safetensors",
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
    ]:
        hf_hub_download(MODEL_ID, name, revision=REVISION, local_dir=ROOT / "base", token=False)
    write(
        ROOT / "provision.json",
        {
            "seconds_since_start": time.monotonic(),
            "base_files": {
                p.name: digest(p.read_bytes()) for p in (ROOT / "base").glob("*") if p.is_file()
            },
        },
    )


def fit_export(*, fit_models=True):
    from research.cpu_distillation.cpu import export
    from research.cpu_distillation.models import Student
    from research.cpu_distillation.train import run

    if fit_models:
        run(PUBLIC, ROOT / "base", ROOT / "students")
    Student(ROOT / "base", "bi").save(ROOT / "students/control")
    exports = {}
    validation = [q for q in read(PUBLIC / "queries-trainval.json") if q["split"] == "validation"]
    documents = read(PUBLIC / "documents.json.gz")
    samples = [(q["text"], documents[str(q["anchor_id"])]["evidence"]) for q in validation]
    bi_samples = [q["text"] for q in validation] + [
        documents[str(q["anchor_id"])]["semantic_text"] for q in validation
    ]
    for name, kind in [("bi", "bi"), ("cross", "cross"), ("control", "bi")]:
        exports[name] = export(
            ROOT / "students" / name,
            kind,
            samples if kind == "cross" else bi_samples,
        )
    write(ROOT / "students/exports.json", exports)
    # Selection/export hashes are frozen before any held-out ranking or labels.
    write(
        ROOT / "students/selection-freeze.json",
        {
            "selection_sha256": digest((ROOT / "students/selection.json").read_bytes()),
            "exports": exports,
            "test_labels_accessed": False,
        },
    )


def main(stage):
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["USE_TF"] = "0"
    os.environ["USE_FLAX"] = "0"
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    started = time.perf_counter()
    if stage == "provision":
        provision()
    elif stage == "teacher":
        from research.cpu_distillation.teacher import trainval

        trainval(PUBLIC, ROOT / "teacher-models")
    elif stage == "fit":
        fit_export()
    elif stage == "export":
        fit_export(fit_models=False)
    elif stage == "evaluate":
        from research.cpu_distillation.evaluate import run

        run(PUBLIC, ROOT / "students", ROOT / "teacher-models")
    elif stage == "pack":
        files = [
            p
            for p in (ROOT / "students").rglob("*")
            if p.is_file()
            and ".cache" not in p.parts
            and not (p.parent.name == "control" and p.suffix == ".safetensors")
        ]
        files += [
            PUBLIC / name
            for name in [
                "teacher-trainval.json.gz",
                "training-audit.json",
                "evaluation.json.gz",
                "evaluation-summary.json",
            ]
            if (PUBLIC / name).exists()
        ]
        files += list(ROOT.glob("*-complete.json")) + [ROOT / "provision.json"]
        files += [p for p in ROOT.glob("quantization-*.json")]
        with zipfile.ZipFile("/content/cravewise-results.zip", "w", zipfile.ZIP_STORED) as archive:
            for path in files:
                archive.write(path, path.relative_to(ROOT).as_posix())
        write(
            ROOT / "result-manifest.json",
            {
                p.relative_to(ROOT).as_posix(): {
                    "bytes": p.stat().st_size,
                    "sha256": digest(p.read_bytes()),
                }
                for p in files
            },
        )
        print(
            {
                "archive_bytes": Path("/content/cravewise-results.zip").stat().st_size,
                "archive_sha256": digest(Path("/content/cravewise-results.zip").read_bytes()),
            },
            flush=True,
        )
    else:
        raise ValueError("Unknown stage")
    gc.collect()
    write(ROOT / f"{stage}-complete.json", {"elapsed_seconds": time.perf_counter() - started})


if __name__ == "__main__":
    main(sys.argv[1])
