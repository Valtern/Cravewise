"""Build offline, blind review assignments and convert adjudicated records locally."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = "cravewise-review-assignment-v1"


def digest(s):
    return hashlib.sha256((SEED + ":" + s).encode("utf-8")).digest()


def assign(packet):
    pairs = []
    seen_queries, seen_cards = set(), set()
    for query in packet["queries"]:
        qid = query["id"]
        if qid in seen_queries:
            raise ValueError("Duplicate query ID")
        seen_queries.add(qid)
        for card in query["cards"]:
            cid = card["card_id"]
            if cid in seen_cards:
                raise ValueError("Duplicate card ID")
            seen_cards.add(cid)
            pairs.append(
                {
                    "query_id": qid,
                    "text": query["text"],
                    "constraints": query["constraints"],
                    "card_id": cid,
                    "name": card["name"],
                    "evidence": card["evidence"],
                }
            )
    if not pairs:
        raise ValueError("Empty packet")
    pairs.sort(key=lambda row: digest("primary:" + row["card_id"]))
    groups = [[], [], [], []]
    owners = {}
    for i, pair in enumerate(pairs):
        owner = i % 4
        owners[pair["card_id"]] = owner
        groups[owner].append(pair)
    # Round half up; each selected pair gets exactly one independent second assignment.
    n = (len(pairs) * 15 + 50) // 100
    duplicates = sorted(pairs, key=lambda row: digest("overlap:" + row["card_id"]))[:n]
    for pair in duplicates:
        owner = owners[pair["card_id"]]
        candidates = [i for i in range(4) if i != owner]
        target = min(
            candidates,
            key=lambda i: (len(groups[i]), digest("tie:" + pair["card_id"] + ":" + str(i))),
        )
        groups[target].append(pair)
    for group in groups:
        group.sort(key=lambda row: digest("order:" + row["card_id"]))
    return groups


def convert(rows, mapping):
    result, seen = [], set()
    for row in rows:
        card = row["card_id"]
        if card in seen or card not in mapping or mapping[card]["query_id"] != row["query_id"]:
            raise ValueError("Duplicate, unknown, or mismatched blind ID")
        grade = row["grade"]
        if type(grade) is not int or grade not in (0, 1, 2):
            raise ValueError("Only explicit adjudicated numeric grades can be converted")
        seen.add(card)
        result.append(
            {"query_id": row["query_id"], "recipe_id": mapping[card]["recipe_id"], "grade": grade}
        )
    return {"judgments": result, "answerability_reviews": []}


def read_json(path):
    data = Path(path).read_bytes()
    return json.loads(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def build(packet_path, output, *, cards_per_session=None):
    if cards_per_session is not None and cards_per_session < 1:
        raise ValueError("cards_per_session must be positive")
    packet = read_json(packet_path)
    groups = assign(packet)
    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    shell = (HERE / "review.html").read_text(encoding="utf-8")
    packet_sha = hashlib.sha256(Path(packet_path).read_bytes()).hexdigest()
    sessions = {}
    for i, rows in enumerate(groups, 1):
        if cards_per_session is None:
            parts = [(str(i), rows)]
        else:
            parts = [
                (
                    f"{i}-size{cards_per_session}-part{start // cards_per_session + 1:02d}",
                    rows[start : start + cards_per_session],
                )
                for start in range(0, len(rows), cards_per_session)
            ]
        sessions[str(i)] = {}
        for assignment, cards in parts:
            data = {"assignment": assignment, "packet_sha256": packet_sha, "cards": cards}
            encoded = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace(
                "<", "\\u003c"
            )
            filename = f"assignment-{assignment}.html"
            (out / filename).write_text(
                shell.replace("/*ASSIGNMENT_DATA*/", encoded), encoding="utf-8"
            )
            sessions[str(i)][filename] = len(cards)
    total = sum(len(q["cards"]) for q in packet["queries"])
    summary = {
        "development_only": True,
        "packet_sha256": packet_sha,
        "queries": len(packet["queries"]),
        "unique_pairs": total,
        "overlap_pairs": (total * 15 + 50) // 100,
        "overlap_definition": (
            "fraction of unique query-card pairs assigned to exactly two different reviewers"
        ),
        "assignment_counts": [len(g) for g in groups],
        "seed": SEED,
    }
    if cards_per_session is not None:
        summary["cards_per_session"] = cards_per_session
        summary["sessions_by_assignment"] = sessions
    (out / "assignment-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    for name in ("README.md", "genuine-cravings-instructions.md", "genuine-cravings-template.csv"):
        (out / name).write_bytes((HERE / name).read_bytes())
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--packet", required=True)
    b.add_argument("--output", required=True)
    b.add_argument(
        "--cards-per-session",
        type=int,
        help="Split each reviewer’s assignment into short offline files",
    )
    c = sub.add_parser("convert")
    c.add_argument("--adjudicated", required=True)
    c.add_argument("--map", required=True)
    c.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.command == "build":
        build(args.packet, args.output, cards_per_session=args.cards_per_session)
    else:
        data = read_json(args.adjudicated)
        rows = data if isinstance(data, list) else data["records"]
        Path(args.output).write_text(
            json.dumps(convert(rows, read_json(args.map)), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
