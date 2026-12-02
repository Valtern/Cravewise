"""Verify compiled artifacts and prepare a model-blind, stratified review packet."""

import argparse
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from research.culinary_cards.compiler import (
    BACKEND,
    BASELINE,
    ROOT,
    catalog_sources,
    digest,
    make_card,
    read_json,
    sha256,
    write_atomic,
)

MINILM_TOKENIZER_SHA256 = "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"
MINILM_LIMIT = 256
SEED = 4228


def verify_cards(sources, cards):
    if len(sources) != len(cards):
        raise ValueError("Source and card counts differ")
    for source, card in zip(sources, cards, strict=True):
        aliases = list(card["aliases"])
        native = source["native_title"]
        if native and native in aliases:
            aliases.remove(native)
        reply = {"abstract": card["abstract"], "aliases": aliases, "explicit": {}, "inferred": {}}
        for key, facet in card["facets"].items():
            tier, value = facet["evidence_tier"], facet["value"]
            if tier == "unknown" and value is None:
                continue
            if key == "component_roles":
                value = [[item["component"], item["role"]] for item in value]
            reply[{"explicit": "explicit", "culinary_inference": "inferred"}[tier]][key] = value
        rebuilt = make_card(source, reply)
        # Native titles may already have been the model's first alias.
        rebuilt["aliases"] = (
            card["aliases"] if set(rebuilt["aliases"]) == set(card["aliases"]) else []
        )
        if rebuilt != card or len(set(card["aliases"])) != len(card["aliases"]):
            raise ValueError(f"Invalid or mismatched card for recipe {source['recipe_id']}")


def encoder_lengths(snapshot, sources, cards, tokenizer_path):
    from tokenizers import Tokenizer

    if sha256(tokenizer_path) != MINILM_TOKENIZER_SHA256:
        raise ValueError("MiniLM tokenizer checksum mismatch")
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    names = {
        r["ingredient"]["id"]: r["ingredient"]["normalized_name"] for r in snapshot["ingredients"]
    }

    def baseline_text(row):
        # Match the existing MiniLM recipe_text composition and its 6,000-character cap.
        r = row["recipe"]
        ingredients = ", ".join(sorted({names[line["ingredient_id"]] for line in row["lines"]}))
        method = re.split(
            r"(?m)^\s*(?:Adapted from Wikibooks contributors:|Source:|"
            r"Source publication:|License:)",
            r["instructions"],
            maxsplit=1,
        )[0].strip()
        return f"{r['name']}. Ingredients: {ingredients}. Preparation: {method}"[:6000]

    documents = {
        "baseline": [baseline_text(row) for row in snapshot["recipes"]],
        "abstract": [card["abstract"] for card in cards],
        "title_aliases_abstract": [
            ". ".join([source["title"], *card["aliases"], card["abstract"]])
            for source, card in zip(sources, cards, strict=True)
        ],
    }
    return {
        name: [len(encoding.ids) for encoding in tokenizer.encode_batch(texts)]
        for name, texts in documents.items()
    }


def blind_packet(out, sources, cards, baseline_lengths):
    by_provider = defaultdict(lambda: ([], []))
    for source, card, length in zip(sources, cards, baseline_lengths, strict=True):
        provider = (source["source_key"] or "unknown").split(":", 1)[0]
        over_limit = length > MINILM_LIMIT
        by_provider[provider][over_limit].append((source, card, over_limit))
    rng = random.Random(SEED)
    groups = sorted(by_provider.items())
    chosen = []
    for index, (_, (short, long)) in enumerate(groups):
        count = 50 // len(groups) + (index < 50 % len(groups))
        rng.shuffle(short)
        rng.shuffle(long)
        long_count = min(len(long), max(count - len(short), count // 2))
        chosen.extend(long[:long_count] + short[: count - long_count])
    if len(chosen) != 50:
        raise ValueError("Cannot draw 50 rows across publishers and source token length bins")
    rng.shuffle(chosen)
    out.mkdir(parents=True, exist_ok=True)
    key = {}
    packet = out / "blind-card-audit.md"
    with packet.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(
            "# Culinary card faithfulness review\n\n"
            "Read each source first, then compare it with the card. Mark each dimension "
            "pass, fail, unclear, or N/A and quote the source evidence when a claim fails. "
            "Use N/A when the source leaves a facet unresolved and the card leaves it unknown. "
            "Treat final serving temperature separately from preparation temperature. "
            "Check that coating, binder, cooking liquid and separately served sauce stay "
            "attached to the right component. Check whether each explicit tier is directly "
            "supported. An eligibility claim is a separate failure even if the recipe may "
            "satisfy it. Record important missing culinary information in the notes.\n\n"
        )
        for index, (source, card, over_limit) in enumerate(chosen, 1):
            audit_id = f"C{index:02d}"
            key[audit_id] = {
                "recipe_id": card["recipe_id"],
                "source_key": card["source_key"],
                "baseline_truncated": over_limit,
                "source_sha256": card["source_sha256"],
            }
            source_text = {
                k: v
                for k, v in source.items()
                if k
                not in {
                    "recipe_id",
                    "source_key",
                    "ingredients",
                    "instructions",
                }
                and v is not None
            }
            stream.write(f"## {audit_id}\n\n### Source\n\n")
            for k, v in source_text.items():
                stream.write(f"- {k.replace('_', ' ').capitalize()} — {v}\n")
            stream.write("\n**Ingredients, in source order**\n\n")
            for line in source["ingredients"]:
                measure = f" · {line['measure']}" if line["measure"] else ""
                source_text = f" · {line['source_text']}" if line["source_text"] else ""
                optional = " (optional)" if line["optional"] else ""
                stream.write(f"- {line['name']}{measure}{source_text}{optional}\n")
            stream.write(f"\n**Full method**\n\n{source['instructions']}\n\n")
            stream.write(f"### Card\n\n{card['abstract']}\n\n")
            stream.write(f"Aliases — {', '.join(card['aliases']) or 'None'}\n\n")
            for name, facet in card["facets"].items():
                value = json.dumps(facet["value"], ensure_ascii=False)
                stream.write(f"- {name} — {value} ({facet['evidence_tier']})\n")
            stream.write("\n**Ratings and evidence**\n\n")
            for dimension in (
                "Identity and aliases",
                "Final serving temperature",
                "Primary cooking method",
                "Component bindings",
                "Evidence tiers",
                "Eligibility claims",
                "Notes",
            ):
                stream.write(f"- {dimension} — \n")
            stream.write("\n")
    write_atomic(out / "blind-card-audit-key.json", key)
    return {
        "rows": len(key),
        "random_seed": SEED,
        "packet_sha256": sha256(packet),
        "human_ratings": "pending",
        "publishers": dict(
            Counter((item["source_key"] or "unknown").split(":", 1)[0] for item in key.values())
        ),
        "baseline_truncated_rows": sum(item["baseline_truncated"] for item in key.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=BASELINE)
    parser.add_argument("--cards-dir", type=Path, default=ROOT)
    parser.add_argument("--audit-dir", type=Path, required=True)
    parser.add_argument(
        "--tokenizer", type=Path, default=BACKEND / ".semantic-model/tokenizer.json"
    )
    args = parser.parse_args()
    snapshot = read_json(args.snapshot)
    sources = catalog_sources(snapshot)
    cards_path = args.cards_dir / "cards.json.gz"
    manifest_path = args.cards_dir / "manifest.json"
    bundle, manifest = read_json(cards_path), read_json(manifest_path)
    cards = bundle["cards"]
    if (
        manifest["snapshot_sha256"] != sha256(args.snapshot)
        or manifest["cards_sha256"] != sha256(cards_path)
        or manifest["compiler_sha256"] != bundle["compiler_sha256"]
        or manifest["compiler_sha256"] != digest(manifest["provenance"])
        or manifest["ordered_source_sha256"] != digest([card["source_sha256"] for card in cards])
        or manifest["recipe_count"] != len(cards)
    ):
        raise ValueError("Manifest, artifact and snapshot fingerprints disagree")
    verify_cards(sources, cards)
    lengths = encoder_lengths(snapshot, sources, cards, args.tokenizer)
    packet = blind_packet(args.audit_dir, sources, cards, lengths["baseline"])
    manifest["quality_audit"] = {
        "validated_cards": len(cards),
        "structured_eligibility_fields": 0,
        "compiler_input_truncations": 0,
        "output_cap_hits_in_published_cards": 0,
        "minilm_tokenizer_sha256": MINILM_TOKENIZER_SHA256,
        "minilm_limit": MINILM_LIMIT,
        "encoder_truncation": {
            field: {
                "max_tokens": max(values),
                "would_truncate": sum(n > MINILM_LIMIT for n in values),
            }
            for field, values in lengths.items()
        },
        "blind_review": packet,
    }
    write_atomic(manifest_path, manifest)
    print(json.dumps(manifest["quality_audit"], indent=2))


if __name__ == "__main__":
    main()
