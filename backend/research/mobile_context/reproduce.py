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
from research.mobile_context.resources import jsonl, prepare_device_records, summarize
from research.mobile_context.trial import HERE, ROOT, collect

FILES = [
    "acceptance.json",
    "power.jsonl",
    "token-reference.json",
    "pss-samples.json",
    "rank-gpu.jsonl",
    "rank-gpu-device.txt",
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


def compare_app_orders(power_path, orders):
    heads = {case["id"]: case["orders"] for case in orders["queries"]}
    original = read(ROOT / "mobile_search/phone-orders.json.gz")
    comparisons = []
    for row in jsonl(power_path):
        if "mode" not in row:
            continue
        q, mode = row["id"], row["mode"]
        head = heads[q][mode]
        expected = head + original[q][len(head) :]
        actual = [int(rid) for rid in row["ordered_ids"]]
        assert len(expected) == len(actual) and set(expected) == set(actual)
        comparisons.append(
            {
                "query": q,
                "mode": mode,
                "first_five_identical": actual[:5] == expected[:5],
                "full_order_identical": actual == expected,
                "displayed": actual[:5],
                "batch_top_five": expected[:5],
            }
        )
    assert len(comparisons) == 12
    return comparisons


def pack(directory):
    prepare_device_records(directory)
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
        orders = read(d / "orders.json")
        resources = summarize(d)
        resources["app_vs_batch_orders"] = compare_app_orders(d / "power.jsonl", orders)
        artifacts = {
            "orders.json.gz": orders,
            "quality.json.gz": metrics,
            "resources.json": resources,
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
