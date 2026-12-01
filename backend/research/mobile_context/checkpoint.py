"""Replay only captured handset observations and report a separate shortlist ceiling."""

import argparse
import json
import tempfile
from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from research.cpu_distillation.data import read, write
from research.mobile_context.evaluate import key, load_grades, tally
from research.mobile_context.resources import prepare_device_records, stage_data
from research.mobile_context.shortlist_bounds import analyze
from research.mobile_context.trial import CHECK, HEAD, HERE, load_scores, ordered, sources

ARCHIVE = HERE / "handset-checkpoint.zip"
FILES = (
    "rank.jsonl",
    "rank-sensors.tsv",
    "verify-initial.jsonl",
    "verify-initial-sensors.tsv",
    "rank-smoke.jsonl",
    "verify-smoke.jsonl",
    "rank-gpu.jsonl",
    "rank-gpu-device.txt",
    "acceptance.json",
    "pss-samples.json",
)


def capture(directory):
    prepare_device_records(directory)
    with ZipFile(ARCHIVE.with_suffix(".partial"), "w") as z:
        for name in FILES:
            text = (directory / name).read_text("utf-8-sig")
            z.writestr(ZipInfo(name, (2026, 12, 2, 0, 0, 0)), text.encode(), ZIP_DEFLATED, 9)
    ARCHIVE.with_suffix(".partial").replace(ARCHIVE)


def reconstruct(directory):
    rank = load_scores(directory / "rank.jsonl", "rank")
    verify = load_scores(directory / "verify-initial.jsonl", "verify")
    cases, _ = sources()
    expected = {f"{q}:{rid}" for q, _, guard, e in cases if not guard for rid in e[:HEAD]}
    assert set(rank) == expected and set(verify) <= expected
    grades = load_grades(HERE / "grades.json")
    broad = {name: Counter() for name in ("embed", "rerank")}
    matched = {name: Counter() for name in ("embed", "rerank", "verifier", "combined")}
    measured = {}
    for q, _, guard, embed in cases:
        h = embed[:HEAD]
        arms = {"embed": h, "rerank": h if guard else ordered(h, rank, q, HEAD)}
        for arm, ids in arms.items():
            broad[arm].update(tally([grades[key(q, i)] for i in ids[:5]])["observed"])
        if guard or any(f"{q}:{rid}" not in verify for rid in h):
            continue
        arms["verifier"] = ordered(h, verify, q, CHECK)
        arms["combined"] = ordered(arms["rerank"], verify, q, CHECK)
        measured[q] = {}
        for arm, ids in arms.items():
            labels = [grades[key(q, i)] for i in ids[:5]]
            matched[arm].update(tally(labels)["observed"])
            measured[q][arm] = {"top5": ids[:5], "grades": labels}
    pss = read(directory / "pss-samples.json")
    return {
        "cohort": len(cases),
        "guarded": sum(guard for _, _, guard, _ in cases),
        "ranker_pairs": len(rank),
        "verifier_pairs": len(verify),
        "embedding_and_reranker_on_full_cohort": broad,
        "all_four_arms_on_fully_measured_unguarded_queries": matched,
        "fully_measured_query_results": measured,
        "shortlist_limits_independent_of_verifier_order": analyze(directory),
        "reranker_batch_resources": stage_data(directory, "rank"),
        "typed_combined_search": read(directory / "acceptance.json"),
        "three_process_pss_samples": len(pss),
        "peak_three_process_pss_including_swap_kib": max(sum(a[0] for a in v) for v in pss),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path)
    args = parser.parse_args()
    if args.capture:
        capture(args.capture)
    with tempfile.TemporaryDirectory() as temp, ZipFile(ARCHIVE) as archive:
        assert set(archive.namelist()) == set(FILES)
        for name in FILES:
            (Path(temp) / name).write_bytes(archive.read(name))
        result = reconstruct(Path(temp))
    output = HERE / "handset-checkpoint.json"
    if args.capture:
        write(output, result)
    else:
        assert read(output) == result
    print(json.dumps({k: result[k] for k in ("ranker_pairs", "verifier_pairs", "cohort")}))


if __name__ == "__main__":
    main()
