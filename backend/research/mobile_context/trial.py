"""Prepare the public contextual trial, collect real Android scores and reconstruct ablations."""

import argparse
import json
import math
from pathlib import Path

from app.services import craving_reranker as reranker
from app.services import craving_verifier as verifier
from app.services.semantic import query_status
from research.cpu_distillation.data import read, write
from research.known_item.dataset import frozen_catalog
from research.mobile_search.prepare import ROOT

HERE = Path(__file__).parent
HEAD = 8
CHECK = 6


def sources():
    frozen = read(ROOT / "source_choices/rankings.json.gz")
    _, sha, catalog, eligible = frozen_catalog()
    assert sha == frozen["snapshot_sha256"] and eligible == frozen["eligible"]
    queries = {row["id"]: row["query"] for row in read(ROOT / "source_choices/fresh.json")}
    orders = read(ROOT / "mobile_search/phone-orders.json.gz")
    cases = []
    for row in frozen["rows"]:
        q = row["id"]
        guard = bool(query_status(queries[q]))
        embed = row["ordinary"]["order"] if guard else orders[q]
        assert len(embed) == len(eligible) and set(embed) == set(eligible)
        cases.append((q, queries[q], guard, embed))
    assert len(cases) == 64 and sum(x[2] for x in cases) == 15
    return cases, {
        "rank_prefix": reranker.PREFIX,
        "rank_instruction": reranker.INSTRUCTION,
        "rank_suffix": reranker.SUFFIX,
        "verify_prefix": "<|im_start|>system\n"
        + verifier.INSTRUCTION
        + "<|im_end|>\n<|im_start|>user\n",
        "verify_suffix": "<|im_end|>\n<|im_start|>assistant\n",
        "evidence": {str(i): reranker.recipe_evidence(catalog[i]) for i in eligible},
    }


def clean(text):
    return text.replace("<|", "< ").replace("|>", " >")


def prompt(data, stage, query, text):
    if stage == "rank":
        content = f"<Instruct>: {data['rank_instruction']}\n<Query>: {query}\n<Document>: {text}"
        return data["rank_prefix"], clean(content), data["rank_suffix"]
    user = clean(json.dumps({"craving": query}, ensure_ascii=False))
    return data["verify_prefix"] + user + "\nRecipe evidence: ", clean(text), data["verify_suffix"]


def wire(row_id, parts):
    return "\t".join([row_id, *(p.encode().hex() for p in parts)]) + "\n"


def prepare(directory):
    directory.mkdir(exist_ok=True, parents=True)
    cases, data = sources()
    write(directory / "context.json", data)
    for stage in ("rank", "verify"):
        # The verifier scores the whole eight-card union once, permitting paired ablations.
        # Only the top six of each input order affect its published ordering.
        with (directory / f"{stage}.tsv").open("w", encoding="ascii", newline="\n") as f:
            for q, text, guard, order in cases:
                if not guard:
                    for rid in order[:HEAD]:
                        f.write(
                            wire(
                                f"{q}:{rid}", prompt(data, stage, text, data["evidence"][str(rid)])
                            )
                        )
        with (directory / f"{stage}-smoke.tsv").open("w", encoding="ascii", newline="\n") as f:
            for name, doc in (
                (
                    "positive",
                    "A cold cucumber salad. Slice fresh cucumber, "
                    "toss with vinegar and serve chilled.",
                ),
                ("negative", "Roast beef. Roast the beef and serve it hot with gravy."),
            ):
                f.write(wire(name, prompt(data, stage, "cold cucumber salad", doc)))


def load_scores(path, stage):
    scores = {}
    ready = 0
    for line in path.read_text("utf-8-sig").splitlines():
        row = json.loads(line)
        if "id" not in row:
            if row.get("ready") is not True or row.get("stage") != stage or "load_ms" not in row:
                raise ValueError("Unexpected engine event")
            ready += 1
            continue
        p = row["probs"]
        expect = 2 if stage == "rank" else 4
        if (
            len(p) != expect
            or not all(math.isfinite(v) and 0 <= v <= 1 for v in p)
            or abs(sum(p) - 1) > 1e-5
        ):
            raise ValueError("Invalid evaluation probabilities")
        score = p[1] if stage == "rank" else verifier.expected_grade(p)
        if (
            not math.isfinite(row["score"])
            or abs(score - row["score"]) > 1e-5
            or row["id"] in scores
        ):
            raise ValueError("Duplicate row or inconsistent score")
        scores[row["id"]] = row
    if not ready or not scores:
        raise ValueError("Incomplete device run")
    return scores


def ordered(head, rows, q, size):
    return sorted(head[:size], key=lambda rid: -round(rows[f"{q}:{rid}"]["score"], 6)) + head[size:]


def collect(directory, output):
    cases, _ = sources()
    rank, verify = (load_scores(directory / f"{s}.jsonl", s) for s in ("rank", "verify"))
    expected = {f"{q}:{rid}" for q, _, g, order in cases if not g for rid in order[:HEAD]}
    assert set(rank) == set(verify) == expected
    queries = []
    for q, _, guard, embed in cases:
        head = embed[:HEAD]
        coarse = head if guard else ordered(head, rank, q, HEAD)
        direct = head if guard else ordered(head, verify, q, CHECK)
        combined = coarse if guard else ordered(coarse, verify, q, CHECK)
        queries.append(
            {
                "id": q,
                "orders": {
                    "embed": head,
                    "rerank": coarse,
                    "verifier": direct,
                    "combined": combined,
                },
            }
        )
    write(output, {"queries": queries})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "collect"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path, default=HERE / "orders.json.gz")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.directory)
    else:
        collect(args.directory, args.output)
