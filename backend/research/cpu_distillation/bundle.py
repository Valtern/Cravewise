"""Build a small allowlisted archive, never a checkout or study-directory upload."""

import argparse
import zipfile
from pathlib import Path

from research.cpu_distillation.data import ROOT, digest, write

MODULES = ["data", "models", "teacher", "train", "cpu", "lifecycle", "stages", "evaluate"]
SERVICES = ["craving_plan", "craving_reranker", "craving_verifier", "craving_pipeline"]
INPUTS = [
    "documents.json.gz",
    "payload.json.gz",
    "queries-trainval.json",
    "queries-test.json",
    "input-freeze.json",
    "source-freeze.json",
]


def build(public, output):
    files = {f"research/cpu_distillation/{n}.py": ROOT / f"{n}.py" for n in MODULES}
    files.update(
        {f"app/services/{n}.py": ROOT.parents[1] / "app/services" / f"{n}.py" for n in SERVICES}
    )
    files.update({f"public/{n}": public / n for n in INPUTS})
    if any(not p.is_file() for p in files.values()):
        raise ValueError("Incomplete allowlisted public inputs")
    manifest = {
        n: {"bytes": p.stat().st_size, "sha256": digest(p.read_bytes())} for n, p in files.items()
    }
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, path in files.items():
            archive.writestr(name, path.read_bytes())
    write(output.with_suffix(".manifest.json"), manifest)
    print(
        {
            "files": len(files),
            "bytes": output.stat().st_size,
            "sha256": digest(output.read_bytes()),
            "human_records": 0,
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.public, args.output)
