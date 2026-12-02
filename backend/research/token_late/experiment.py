"""Single frozen round: offline index, complete rankings, consumed-label diagnostics."""

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

import numpy as np

from app.services import semantic
from app.services.source_evidence import source_text
from research.cpu_distillation.data import read, write
from research.known_item.dataset import frozen_catalog
from research.phase2.verify import memory
from research.token_late.encoder import REVISION, Encoder, chunks, late_scores

ROOT = Path(__file__).parent
MODES = ("ordinary", "current", "token_late")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(model, destination):
    _, sha, recipes, eligible = frozen_catalog()
    start = time.monotonic()
    encoder = Encoder(model)
    vectors, offsets, sources = [], [0], {}
    for rid in eligible:
        text = source_text(recipes[rid])
        sources[str(rid)] = hashlib.sha256(text.encode()).hexdigest()
        token_batches = list(chunks(encoder.tokens(text)))
        encoded = []
        for i in range(0, len(token_batches), 8):
            encoded.extend(encoder.documents(token_batches[i : i + 8]))
        block = np.concatenate(encoded)
        vectors.append(block)
        offsets.append(offsets[-1] + len(block))
    np.savez(destination, vectors=np.concatenate(vectors), offsets=np.array(offsets), ids=eligible)
    meta = {
        "snapshot_sha256": sha,
        "model_revision": REVISION,
        "source_sha256": sources,
        "index_sha256": digest(destination),
        "tokens": offsets[-1],
        "bytes": destination.stat().st_size,
        "build_seconds": time.monotonic() - start,
        "memory": memory(),
    }
    write(destination.with_suffix(".json"), meta)
    print(json.dumps({k: v for k, v in meta.items() if k != "source_sha256"}), flush=True)


def summarize(rows):
    result = {}
    for mode in MODES:
        consumed = [r for r in rows if r["kind"] == "consumed"]
        result[mode] = {
            "first": {
                key: sum(r["first"][mode] == key for r in consumed)
                for key in ("useful", "other", "unknown")
            },
            "means": {
                k: statistics.mean(r["metrics"][mode][k] for r in consumed)
                for k in consumed[0]["metrics"][mode]
            },
            "paired_vs_ordinary": {},
        }
        for key in ("useful_request_lower", "complete_request_lower", "useful_p5_lower"):
            differences = [
                r["metrics"][mode][key] - r["metrics"]["ordinary"][key] for r in consumed
            ]
            result[mode]["paired_vs_ordinary"][key] = {
                "wins": sum(x > 0 for x in differences),
                "losses": sum(x < 0 for x in differences),
                "ties": sum(x == 0 for x in differences),
            }
    elapsed = [r["seconds"]["token_late"] for r in rows]
    result["added_latency"] = {
        "median": statistics.median(elapsed),
        "p95": sorted(elapsed)[int((len(elapsed) - 1) * 0.95)],
        "max": max(elapsed),
    }
    return result


def run(model, index, output):
    from research.source_aware.evaluate import bounds

    _, sha, recipes, eligible = frozen_catalog()
    meta = read(index.with_suffix(".json"))
    assert meta["snapshot_sha256"] == sha and meta["index_sha256"] == digest(index)
    assert meta["model_revision"] == REVISION
    assert meta["source_sha256"] == {
        str(r): hashlib.sha256(source_text(recipes[r]).encode()).hexdigest() for r in eligible
    }
    before = memory()
    start = time.monotonic()
    encoder = Encoder(model)
    data = np.load(index, allow_pickle=False)
    vectors, offsets = data["vectors"], data["offsets"]
    assert data["ids"].tolist() == eligible
    positions = {rid: i for i, rid in enumerate(eligible)}
    startup = time.monotonic() - start
    loaded = memory()
    old = read(ROOT.parent / "dish_stage/results.json.gz")
    labels = read(ROOT.parent / "cpu_distillation/evaluation.json.gz")["results"]
    baseline = semantic.Encoder(Path(".semantic-model"))
    dense_cache = semantic.load_vectors()
    dense = np.array(
        [dense_cache[semantic.fingerprint(semantic.recipe_text(recipes[r]))] for r in eligible],
        dtype=np.float32,
    )
    rows = []
    for previous in old["rows"]:
        query, ordinary = previous["text"], previous["orders"]["ordinary"]
        start = time.monotonic()
        status = semantic.query_status(query)
        vector = baseline.encode([query])[0]
        scores = np.einsum("ij,j->i", dense, vector)
        reproduced = (
            eligible
            if status
            else sorted(
                eligible, key=lambda r: (-round(float(scores[positions[r]]), 6), positions[r])
            )
        )
        assert reproduced == ordinary, previous["id"]
        baseline_seconds = time.monotonic() - start
        start = time.monotonic()
        fallback, head_scores = None, {}
        candidate = ordinary
        if not status:
            try:
                q = encoder.query(query)
            except ValueError as exc:
                fallback = str(exc)
            else:
                values = late_scores(q, vectors, offsets, [positions[r] for r in ordinary[:50]])
                head_scores = dict(zip(ordinary[:50], map(float, values), strict=True))
                candidate = sorted(ordinary[:50], key=lambda r: -head_scores[r]) + ordinary[50:]
        else:
            fallback = "existing_query_guard"
        assert len(candidate) == len(set(candidate)) == len(eligible)
        assert set(candidate) == set(eligible) and candidate[50:] == ordinary[50:]
        row = {
            "id": previous["id"],
            "text": query,
            "kind": previous["kind"],
            "status": status,
            "fallback": fallback,
            "scores": head_scores,
            "orders": {
                "ordinary": ordinary,
                "current": previous["orders"]["current"],
                "token_late": candidate,
            },
            "seconds": {"ordinary": baseline_seconds, "token_late": time.monotonic() - start},
        }
        if row["kind"] == "consumed":
            grades = labels[row["id"]]["teacher"]["labels"]
            row["metrics"] = {mode: bounds(ids, grades) for mode, ids in row["orders"].items()}
            known = {int(r): max(range(4), key=lambda i: p[i]) for r, p in grades.items()}
            row["first"] = {
                mode: "unknown"
                if ids[0] not in known
                else "useful"
                if known[ids[0]] <= 1
                else "other"
                for mode, ids in row["orders"].items()
            }
        row["top5_names"] = {
            mode: [recipes[r].name for r in ids[:5]] for mode, ids in row["orders"].items()
        }
        rows.append(row)
        print(row["id"], flush=True)
    result = {
        "kind": "Consumed AI development labels and source controls; NOT human validation",
        "snapshot_sha256": sha,
        "protocol_sha256": digest(ROOT / "protocol.md"),
        "model_revision": REVISION,
        "index_sha256": digest(index),
        "startup_seconds": startup,
        "memory": {"before": before, "loaded": loaded, "finished": memory()},
        "summary": summarize(rows),
        "rows": rows,
    }
    write(output, result)
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "run"))
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "results.json.gz")
    args = parser.parse_args()
    if args.action == "build":
        build(args.model, args.index)
    else:
        run(args.model, args.index, args.output)
