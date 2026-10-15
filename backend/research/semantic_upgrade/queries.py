"""Freeze AI-authored intent groups without exposing held-out text in reports."""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent


def freeze(envelope: dict, destination: Path = ROOT) -> dict:
    if envelope["status"] != "SUCCESS" or envelope.get("denied_actions"):
        raise ValueError("Incomplete query-author response")
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", envelope["response"].strip())
    groups = json.loads(raw)["groups"]
    queries = [query for group in groups for query in group["queries"]]
    if (
        len(groups) != 48
        or len({group["id"] for group in groups}) != 48
        or len(queries) != 108
        or len({query["id"] for query in queries}) != 108
        or any(not 0 < len(query["text"]) <= 300 for query in queries)
        or any(len(group["aspects"]) < 2 for group in groups)
        or any(sum(q["language"] == "en" for q in group["queries"]) != 2 for group in groups)
    ):
        raise ValueError("Invalid intent groups/paraphrases")
    by_kind = defaultdict(list)
    for group in groups:
        by_kind[group["kind"]].append(group)
    development, held_out = [], []
    for kind in sorted(by_kind):
        ordered = sorted(
            by_kind[kind],
            key=lambda group: hashlib.sha256(
                ("cravewise-intent-split-v1:" + group["id"]).encode()
            ).hexdigest(),
        )
        for index, group in enumerate(ordered):
            (development if index % 2 == 0 else held_out).append(group)
    while len(development) > 24:
        held_out.append(development.pop())
    while len(held_out) > 24:
        development.append(held_out.pop())
    manifest = {
        "protocol": "fresh-intent-groups-v1",
        "query_author": "Antigravity gemini-3.8-flash-high",
        "conversation_id": envelope["conversation_id"],
        "raw_response_sha256": hashlib.sha256(raw.encode()).hexdigest(),
        "split_rule": (
            "sha256(cravewise-intent-split-v1:group_id), alternate within kind, balance24/24"
        ),
        "judgment_kind": "unjudged AI-authored queries; not human relevance",
        "hash_encoding": "UTF-8 text with normalized LF newlines",
        "design_revision": (
            "First draft rejected before experiments for excessive exact-dish lookup "
            "and aspects adding unrequested ingredients. Revised from generic design "
            "criteria only, without catalog/results/feature lexicon."
        ),
        "splits": {},
    }
    for split, items in [("development", development), ("held_out", held_out)]:
        output = (
            json.dumps(
                {"split": split, "groups": sorted(items, key=lambda group: group["id"])},
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
        path = destination / ("queries-" + split.replace("_", "-") + ".json")
        path.write_text(output, encoding="utf-8", newline="\n")
        manifest["splits"][split] = {
            "groups": len(items),
            "queries": sum(len(group["queries"]) for group in items),
            "kinds": dict(Counter(group["kind"] for group in items)),
            "languages": dict(Counter(q["language"] for group in items for q in group["queries"])),
            "sha256": hashlib.sha256(output.encode()).hexdigest(),
        }
    (destination / "query-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--response", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(freeze(json.loads(args.response.read_text(encoding="utf-8-sig"))), indent=2))
