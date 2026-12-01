"""Pack bounded public handset measurements and reproduce the principal tables offline."""

import argparse
import json
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from research.cpu_distillation.data import read, write
from research.mobile_context.diagnostics import analyze
from research.mobile_context.evaluate import evaluate, load_cases, load_grades
from research.mobile_context.headroom import historical
from research.mobile_context.parity import compare, reference_tokens
from research.mobile_context.resources import process_samples, summarize
from research.mobile_context.trial import HERE, collect

FILES = [
    "acceptance.json",
    "power.jsonl",
    "token-reference.json",
    "pss-samples.json",
    "rank-gpu.jsonl",
    "rank-wide.jsonl",
    "verify-wide.jsonl",
    *(
        name
        for stage in ("rank", "verify")
        for name in (
            stage + ".jsonl",
            stage + "-sensors.tsv",
            stage + "-parity.jsonl",
            stage + "-fresh.jsonl",
            stage + "-parity.log",
            stage + "-smoke.jsonl",
        )
    ),
]
ARCHIVE = HERE / "handset-evidence.zip"


def pack(directory):
    write(
        directory / "pss-samples.json",
        process_samples((directory / "combined-pss.txt").read_text("utf-8-sig")),
    )
    write(
        directory / "token-reference.json",
        {s: reference_tokens(directory, s) for s in ("rank", "verify")},
    )
    with ZipFile(ARCHIVE.with_suffix(".partial"), "w") as z:
        for name in sorted(FILES):
            item = ZipInfo(name, (2026, 12, 2, 0, 0, 0))
            text = (directory / name).read_text("utf-8-sig")
            if name.endswith(".log"):
                text = (
                    "\n".join(line for line in text.splitlines() if line.startswith("CW_TRACE "))
                    + "\n"
                )
            z.writestr(item, text.encode("utf8"), compress_type=ZIP_DEFLATED, compresslevel=9)
    ARCHIVE.with_suffix(".partial").replace(ARCHIVE)


def replay(save=False):
    from research.mobile_context.wide import compare_step

    with tempfile.TemporaryDirectory() as scratch, ZipFile(ARCHIVE) as z:
        d = Path(scratch)
        assert sorted(z.namelist()) == sorted(FILES)
        for name in FILES:
            (d / name).write_bytes(z.read(name))
        collect(d, d / "orders.json")
        grades = load_grades(HERE / "grades.json")
        metrics = evaluate(load_cases(d / "orders.json"), grades)
        assert not metrics["missing_keys"]
        artifacts = {
            "orders.json.gz": read(d / "orders.json"),
            "quality.json.gz": metrics,
            "resources.json": summarize(d),
            "parity.json": compare(d),
            "diagnostics.json": analyze(read(d / "orders.json"), metrics, grades),
            "historical-headroom.json": historical(),
            "full-depth-control.json": compare_step(d, "collect"),
        }
        for name, data in artifacts.items():
            if save:
                write(HERE / name, data)
            else:
                assert read(HERE / name) == data, f"Reproduction mismatch: {name}"
        print(json.dumps({k: v["observed"] for k, v in metrics["models"].items()}, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--capture", type=Path, help="completed raw run; create archival evidence and results"
    )
    args = p.parse_args()
    if args.capture:
        pack(args.capture)
    replay(save=bool(args.capture))
