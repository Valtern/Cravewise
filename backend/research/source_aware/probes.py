"""Scoring-unit probes, separate from guarded full-catalog serving behavior."""

import argparse
import statistics
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort

from app.services.semantic import Encoder, query_status
from app.services.source_evidence import hypothesis
from app.services.source_nli import NliScorer
from research.cpu_distillation.data import read, write

ROOT = Path(__file__).parent


def run(model_dir, encoder_dir, output):
    scorer = NliScorer(model_dir)
    encoder = Encoder(encoder_dir)
    cases = read(ROOT / "legacy-probes.json") + read(ROOT / "fresh-probes.json")["pairs"]
    rows, timings = [], []
    for case in cases:
        queries, docs = case["queries"], case["documents"]
        dense = encoder.encode(queries) @ encoder.encode(docs).T
        variants = {}
        for name, template in [("hypothesis", True), ("raw_query", False)]:
            values = []
            for query in queries:
                start = time.monotonic()
                values.append(
                    scorer.score(
                        docs,
                        [hypothesis(query) if template else query] * 2,
                        deadline=time.monotonic() + 10,
                        run_options=ort.RunOptions(),
                    )
                )
                timings.append(time.monotonic() - start)
            probabilities = np.asarray(values)
            signal = probabilities[:, :, 1] - probabilities[:, :, 0]
            signal[probabilities[:, :, 2] >= probabilities[:, :, :2].max(axis=2)] = 0
            blended = dense + 0.20 * signal
            variants[name] = {
                "probabilities": probabilities.tolist(),
                "signal": signal.tolist(),
                "both_correct": all(signal[i, i] > signal[i, 1 - i] for i in range(2)),
                "blended_both_correct": all(blended[i, i] > blended[i, 1 - i] for i in range(2)),
                "positive_signal_on_mismatch": sum(int(signal[i, 1 - i] > 0) for i in range(2)),
            }
        rows.append(
            {
                "id": case["id"],
                "family": case["family"],
                "live_guards": [query_status(q) for q in queries],
                "dense": dense.tolist(),
                "baseline_both_correct": all(dense[i, i] > dense[i, 1 - i] for i in range(2)),
                "variants": variants,
            }
        )
    write(
        output,
        {
            "kind": "AI-authored scoring-unit diagnostics; not human or full-pipeline accuracy",
            "pairs": len(rows),
            "mismatch_claims": 2 * len(rows),
            "baseline_both_correct": sum(r["baseline_both_correct"] for r in rows),
            "variants": {
                name: {
                    key: sum(r["variants"][name][key] for r in rows)
                    for key in [
                        "both_correct",
                        "blended_both_correct",
                        "positive_signal_on_mismatch",
                    ]
                }
                for name in ["hypothesis", "raw_query"]
            },
            "two_document_latency": {"median": statistics.median(timings), "max": max(timings)},
            "rows": rows,
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model-dir", type=Path, required=True)
    p.add_argument("--encoder-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    run(args.model_dir, args.encoder_dir, args.output)
