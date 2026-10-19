"""Fixed hash-selected 50-question human Recipe-MPR diagnostic, not catalog gold."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from app.services.semantic import Encoder
from research.semantic_upgrade.experiment import write


def run(source, output):
    raw = source.read_bytes()
    data = json.loads(raw)
    selected = sorted(
        data,
        key=lambda row: hashlib.sha256(
            ("cravewise-mpr-diagnostic-v1:" + row["query"]).encode()
        ).hexdigest(),
    )[:50]
    encoder = Encoder(Path(".semantic-model"))
    results = []
    for i, row in enumerate(selected):
        options = list(row["options"].items())
        vectors = np.asarray([encoder.encode([text])[0] for _, text in options])
        scores = vectors @ encoder.encode([row["query"]])[0]
        predicted = options[int(np.argmax(scores))][0]
        results.append({"id": i, **row, "minilm_prediction": predicted})
    write(
        output,
        {
            "upstream": "https://github.com/D3Mlab/Recipe-MPR",
            "revision": "6db37033ed6f2f6371933354369f6912cf85dbb8",
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "items": results,
        },
        compressed=True,
    )
    print(
        json.dumps(
            {
                "questions": len(results),
                "minilm_accuracy": np.mean(
                    [r["minilm_prediction"] == r["answer"] for r in results]
                ),
            }
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    run(args.source, args.output)
