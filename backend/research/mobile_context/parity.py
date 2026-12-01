"""Compare fixed Android anchor pairs against stored historical CUDA classification outputs."""

import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path

import numpy as np

from app.services.craving_verifier import expected_grade
from research.cpu_distillation.data import read, write
from research.mobile_context.trial import ROOT, load_scores, prompt, sources, wire


def anchors():
    data = read(ROOT / "known_item/final-output.json.gz")["results"]
    selected = sorted(
        (q for q in data if q["applied"]),
        key=lambda q: hashlib.sha256(("mobile-context-parity/" + q["id"]).encode()).digest(),
    )[:8]
    for query in selected:
        for pos in (0, 5, 11, 19):
            rid = query["verifier_head"][pos]
            rank = query["condition_scores"][0][query["head"].index(rid)]
            probs = query["full_class_probs"][pos]
            yield query, rid, {"rank": rank, "verify": expected_grade(probs)}


def prepare(directory):
    _, data = sources()
    historical = read(ROOT / "known_item/final-input.json.gz")["documents"]
    for stage in ("rank", "verify"):
        with (directory / f"{stage}-parity.tsv").open("w", encoding="ascii", newline="\n") as f:
            for q, rid, _ in anchors():
                assert historical[str(rid)]["text"] == data["evidence"][str(rid)]
                f.write(
                    wire(
                        f"{q['id']}:{rid}",
                        prompt(data, stage, q["text"], data["evidence"][str(rid)]),
                    )
                )
        # Pair replay in reverse and in a new process tests KV reuse against a fresh prefix.
        rows = (directory / f"{stage}-parity.tsv").read_text("ascii").splitlines()
        (directory / f"{stage}-fresh.tsv").write_bytes((rows[1] + "\n" + rows[0] + "\n").encode())


def compare(directory):
    out = {}
    for stage in ("rank", "verify"):
        mobile = load_scores(directory / f"{stage}-parity.jsonl", stage)
        fresh = load_scores(directory / f"{stage}-fresh.jsonl", stage)
        assert len(mobile) == 32 and len(fresh) == 2
        groups, diffs = {}, []
        for query, rid, original in anchors():
            k = f"{query['id']}:{rid}"
            current = mobile[k]["score"]
            groups.setdefault(query["id"], []).append((original[stage], current))
            diffs.append(abs(current - original[stage]))
        concordant = reverse = ties = 0
        for values in groups.values():
            for a, b in combinations(values, 2):
                sign = (round(a[0], 6) - round(b[0], 6)) * (round(a[1], 6) - round(b[1], 6))
                concordant += sign > 0
                reverse += sign < 0
                ties += sign == 0
        out[stage] = {
            "n": len(mobile),
            "mean_absolute_score_difference": float(np.mean(diffs)),
            "max_absolute_score_difference": max(diffs),
            "concordant_pairs": concordant,
            "reversed_pairs": reverse,
            "ties_on_either": ties,
            "fresh_prefix_max_score_delta": max(
                abs(row["score"] - mobile[k]["score"]) for k, row in fresh.items()
            ),
            "fresh_order_matches": sorted(fresh, key=lambda k: -fresh[k]["score"])
            == sorted(fresh, key=lambda k: -mobile[k]["score"]),
        }
        out[stage]["token_parity"] = compare_tokens(directory, stage)
    return out


def reference_tokens(directory, stage):
    from tokenizers import Tokenizer

    path = directory / f"{stage}-tokenizer.json"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == (
        "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"
    )
    tokenizer = Tokenizer.from_file(str(path))
    expected = {}
    for line in (directory / f"{stage}-parity.tsv").read_text("ascii").splitlines():
        key, *pieces = line.split("\t")
        prefix, body, suffix = [
            tokenizer.encode(bytes.fromhex(p).decode(), add_special_tokens=False).ids
            for p in pieces
        ]
        budget = (1536 if stage == "rank" else 2048) - len(prefix) - len(suffix)
        expected[key] = prefix + body[:budget] + suffix
    assert len(expected) == 32
    return expected


def compare_tokens(directory, stage):
    path = directory / "token-reference.json"
    expected = read(path)[stage] if path.is_file() else reference_tokens(directory, stage)
    traces = {
        v["id"]: v
        for line in (directory / f"{stage}-parity.log").read_text("utf8").splitlines()
        if line.startswith("CW_TRACE ")
        for v in [json.loads(line.removeprefix("CW_TRACE "))]
    }
    assert set(traces) == set(expected) and len(traces) == 32
    matched = sum(ids == traces[k]["ids"] for k, ids in expected.items())
    return {"identical_to_pinned_tokenizer": matched, "total": len(traces)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "compare"])
    p.add_argument("directory", type=Path)
    args = p.parse_args()
    if args.action == "prepare":
        prepare(args.directory)
    else:
        write(Path(__file__).with_name("parity.json"), compare(args.directory))
