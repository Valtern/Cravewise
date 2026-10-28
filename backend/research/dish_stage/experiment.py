"""CPU-only offline comparison; assisted plans are NOT a deployable query parser."""

import argparse
import base64
import hashlib
import statistics
import time
from pathlib import Path

import numpy as np

from app.services import semantic
from app.services.source_aware import INDEX_PATH, INDEX_SHA256, SourceAwareEngine
from app.services.source_evidence import fingerprint, source_text
from research.cpu_distillation.data import read, write
from research.dish_stage.rank import abstains, condition_rank, field_orders, field_rank, head
from research.known_item.dataset import frozen_catalog
from research.phase2.verify import memory
from research.semantic_upgrade.ranking import ordered
from research.source_aware.evaluate import bounds

ROOT = Path(__file__).parent
MODES = ("ordinary", "current", "fields", "identity", "conditions")


class CheapRanker:
    def __init__(self, encoder, recipes, eligible):
        start = time.monotonic()
        self.encoder = encoder
        self.titles = {r: recipes[r].name for r in eligible}
        self.ingredients = {
            r: ", ".join(sorted(x.ingredient.normalized_name for x in recipes[r].ingredients))
            for r in eligible
        }
        self.title_vectors = {}
        for i in range(0, len(eligible), 32):
            ids = eligible[i : i + 32]
            vectors = encoder.encode([self.titles[r] for r in ids])
            self.title_vectors.update(zip(ids, vectors, strict=True))
        assert hashlib.sha256(INDEX_PATH.read_bytes()).hexdigest() == INDEX_SHA256
        index = read(INDEX_PATH)
        vectors = np.frombuffer(base64.b64decode(index["vectors"]), dtype="<f4").reshape(-1, 384)
        self.windows = {}
        for rid in eligible:
            record = index["records"][fingerprint(source_text(recipes[rid]))]
            self.windows[rid] = vectors[[w[2] for w in record["windows"]]]
        self.startup_seconds = time.monotonic() - start

    def rank(self, query, ordinary, plan, status):
        timings = {}
        start = time.monotonic()
        channels = field_orders(query, ordinary, self.titles, self.ingredients)
        fields = ordinary if status else field_rank(ordinary, channels)
        timings["fields"] = time.monotonic() - start
        pool = head(ordinary, channels[0])
        if abstains(plan, status):
            return (
                {"fields": fields, "identity": ordinary, "conditions": ordinary},
                timings | {"identity": 0.0, "conditions": 0.0},
                pool,
                True,
            )
        start = time.monotonic()
        identity = self.encoder.encode([plan["identity"]])[0]
        titles = np.array([self.title_vectors[r] for r in pool])
        title_scores = np.einsum("ij,j->i", titles, identity)[:, None]
        identity_order = condition_rank(ordinary, pool, title_scores)
        identity_seconds = time.monotonic() - start
        start = time.monotonic()
        clauses = [f"{plan['identity']}; {span}" for span in plan["essential"]]
        signals = [title_scores]
        if clauses:
            vectors = self.encoder.encode(clauses)
            signals.append(
                np.array(
                    [np.einsum("ik,jk->ij", self.windows[r], vectors).max(axis=0) for r in pool]
                )
            )
        condition_order = condition_rank(ordinary, pool, np.concatenate(signals, axis=1))
        timings["identity"] = timings["fields"] + identity_seconds
        timings["conditions"] = timings["identity"] + time.monotonic() - start
        return (
            {"fields": fields, "identity": identity_order, "conditions": condition_order},
            timings,
            pool,
            False,
        )


def summarize(rows):
    result = {}
    for mode in MODES:
        consumed = [r for r in rows if r["kind"] == "consumed"]
        keys = consumed[0]["metrics"][mode]
        result[mode] = {
            "means": {k: statistics.mean(r["metrics"][mode][k] for r in consumed) for k in keys},
            "first_known_useful": sum(r["first"][mode] == "useful" for r in consumed),
            "first_unknown": sum(r["first"][mode] == "unknown" for r in consumed),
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
        timings = [r["seconds"][mode] for r in rows if mode in r["seconds"]]
        if timings:
            result[mode]["seconds"] = {
                "median": statistics.median(timings),
                "p95": sorted(timings)[int((len(timings) - 1) * 0.95)],
                "max": max(timings),
            }
    return result


def run(model_dir, output):
    _, sha, recipes, eligible = frozen_catalog()
    frozen = read(ROOT / "frozen.json")
    old = {r["id"]: r for r in read(ROOT.parent / "source_aware/ranking-head8-v2.json.gz")["rows"]}
    previous = read(ROOT.parent / "cpu_distillation/evaluation.json.gz")["results"]
    payload = read(ROOT.parent / "cpu_distillation/input.json.gz")
    assert sha == frozen["snapshot_sha256"]
    queries = [q | {"kind": "consumed"} for q in payload["queries"] if q["split"] == "test"]
    queries += [q | {"kind": "controlled"} for q in frozen["controlled"]]
    before = memory()
    start = time.monotonic()
    encoder = semantic.Encoder(Path(".semantic-model"))
    engine = CheapRanker(encoder, recipes, eligible)
    startup = time.monotonic() - start
    cheap_memory = memory()
    docs = [semantic.recipe_text(recipes[r]) for r in eligible]
    vectors = semantic.load_vectors()
    dense = np.array([vectors[semantic.fingerprint(d)] for d in docs], dtype=np.float32)
    rows = []
    # Neural comparator is loaded AFTER all cheap scores; memory measurements are separate.
    for q in queries:
        start = time.monotonic()
        vector = encoder.encode([q["text"]])[0]
        scores = dict(zip(eligible, np.einsum("ij,j->i", dense, vector), strict=True))
        status = semantic.query_status(q["text"])
        ordinary = eligible if status else ordered(eligible, scores)
        seconds = {"ordinary": time.monotonic() - start}
        if q["kind"] == "consumed":
            assert ordinary == old[q["id"]]["orders"]["ordinary"], q["id"]
        plan = frozen["plans"][q["id"]]
        orders, extra, pool, skipped = engine.rank(q["text"], ordinary, plan, status)
        orders["ordinary"] = ordinary
        seconds.update({k: seconds["ordinary"] + v for k, v in extra.items()})
        rows.append(
            {
                "id": q["id"],
                "text": q["text"],
                "kind": q["kind"],
                "status": status,
                "plan": plan,
                "stage_abstained": skipped,
                "pool": pool,
                "orders": orders,
                "seconds": seconds,
                "cosines": {str(r): float(scores[r]) for r in ordinary},
            }
        )
        print(q["id"], flush=True)
    after_cheap = memory()
    current = SourceAwareEngine(model_dir)
    source_docs = {r: source_text(recipes[r]) for r in eligible}
    for row in rows:
        ordinary = row["orders"]["ordinary"]
        error = None
        if row["kind"] == "consumed":
            order = old[row["id"]]["orders"]["experimental"]
            elapsed = old[row["id"]]["ordinary_seconds"] + old[row["id"]]["experimental_seconds"]
            error = old[row["id"]]["fallback"]
        elif row["status"]:
            order, elapsed = ordinary, row["seconds"]["ordinary"]
            error = "serving_guard"
        else:
            start = time.monotonic()
            try:
                # Query vector injection keeps this offline: no settings or network/model loader.
                from unittest.mock import patch

                with patch.object(
                    semantic, "query_vector", return_value=encoder.encode([row["text"]])[0]
                ):
                    order, _ = current.rank(
                        row["text"],
                        ordinary,
                        source_docs,
                        {r: round(row["cosines"][str(r)], 6) for r in ordinary},
                    )
            except Exception as exc:
                order, error = ordinary, type(exc).__name__ + ": " + str(exc)
            elapsed = row["seconds"]["ordinary"] + time.monotonic() - start
        row["orders"]["current"] = order
        row["seconds"]["current"] = elapsed
        row["current_fallback"] = error
        row["top5_names"] = {
            mode: [recipes[r].name for r in ids[:5]] for mode, ids in row["orders"].items()
        }
        for ids in row["orders"].values():
            assert len(ids) == len(set(ids)) == len(eligible) and set(ids) == set(eligible)
        if row["kind"] == "consumed":
            labels = previous[row["id"]]["teacher"]["labels"]
            row["metrics"] = {mode: bounds(ids, labels) for mode, ids in row["orders"].items()}
            grades = {int(r): max(range(4), key=lambda i: p[i]) for r, p in labels.items()}
            row["first"] = {
                mode: (
                    "unknown"
                    if ids[0] not in grades
                    else "useful"
                    if grades[ids[0]] <= 1
                    else "other"
                )
                for mode, ids in row["orders"].items()
            }
    result = {
        "evidence": "Consumed AI labels and synthetic source tests; NOT human validation",
        "snapshot_sha256": sha,
        "frozen_sha256": hashlib.sha256((ROOT / "frozen.json").read_bytes()).hexdigest(),
        "index_sha256": INDEX_SHA256,
        "eligible": len(eligible),
        "startup_seconds": startup,
        "memory": {
            "before": before,
            "cheap_loaded": cheap_memory,
            "cheap_finished": after_cheap,
            "with_current_nli": memory(),
        },
        "plans_are_assisted": True,
        "plan_acquisition_timing_included": False,
        "summary": summarize(rows),
        "rows": rows,
    }
    write(output, result)
    print(__import__("json").dumps(result["summary"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.model_dir, args.output)
