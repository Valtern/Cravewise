"""Finish rejected generations against the same full sources and pinned local model."""

import argparse
import re
import time
from pathlib import Path

from research.culinary_cards import compiler as c

_COOLING = re.compile(r"\b(?:chill(?:ed)?|refrigerat\w*|cool(?:ed)?|cold)\b", re.I)
_REHEAT = re.compile(
    r"\b(?:reheat\w*|bring.{0,45}?to (?:a |the )?boil|return.{0,35}?to (?:a |the )?boil)\b", re.I
)
_COLD_SERVICE = re.compile(
    r"\b(?:serve[ds]? (?:it |them |the dish )?(?:cold|chilled|at room temperature)"
    r"|cold (?:soup|somen|noodles))\b",
    re.I,
)
_COATING = re.compile(r"\b(?:coat\w*|bread ?crumbs?|crust)\b", re.I)


def resolve_flagged_card(source, record):
    """Apply the reviewed Saba somen correction only to its exact published evidence."""
    if not correction_reason(source, record):
        return
    if (
        source["source_key"] != "maff:maff-en-3529"
        or c.digest(source) != "121b6422b7fe74c1282871f1ff8f2c23f0376ca5015c9e0445998204ee0a2b9b"
    ):
        raise ValueError(f"Unresolved culinary source contradiction: {source['source_key']}")
    card = record["card"]
    record["pre_editorial_abstract"] = card["abstract"]
    card["abstract"] = (
        "Saba somen pairs grilled mackerel with thin somen noodles and green onions. "
        "The fish simmers in a seasoned broth until the liquid reduces. The cook lifts "
        "the mackerel onto the plate and briefly heats the green onions in the strained "
        "broth. The noodles are boiled and rinsed, then added to the broth after it "
        "comes back to a boil with water, sugar, sake and mirin. The noodles and green "
        "onions are arranged around the fish and served with the broth."
    )
    card["facets"]["serving_temp"] = {"evidence_tier": "unknown", "value": None}
    record["editorial_source_steps"] = [1, 3, 4, 5, 6, 7]


def correction_reason(source, record):
    if "card" not in record:
        return "Previous model output failed validation."
    card = record["card"]
    instructions = source["instructions"]
    reheats = list(_REHEAT.finditer(instructions))
    temp = card["facets"]["serving_temp"]["value"]
    if (temp in {"room", "chilled"} or _COLD_SERVICE.search(card["abstract"])) and reheats:
        last = reheats[-1]
        if _COOLING.search(instructions[: last.start()]) and not _COOLING.search(
            instructions[last.end() :]
        ):
            return (
                "The source mentions cooling followed by boiling or reheating. Trace which food "
                "enters the liquid in the final steps. Describe the last operation on that food. "
                "If serving temperature is unresolved, omit serving_temp and all claims that the "
                "finished dish is cold, hot or at room temperature."
            )
    roles = card["facets"]["component_roles"]["value"] or []
    if _COATING.search(instructions) and re.search(r"\bmayonnaise\b", instructions, re.I):
        if any(
            r["role"] == "served_sauce" and re.search(r"mayo|cream", r["component"], re.I)
            for r in roles
        ):
            return (
                "Trace the mayonnaise and any cream to their final use. A layer below crumbs "
                "is a binder or coating. A served sauce needs an actual separate portion on "
                "the finished plate. Omit the role when the source does not resolve it."
            )
    return None


def retry_source(source, previous, reason, tokenizer, model, torch):
    # The full original remains in the prompt, including dietary words in proper names.
    # Those words may not be emitted as eligibility claims in the retrieval projection.
    reply = previous.get("last_reply", "")
    forbidden = sorted({m.group(0).casefold() for m in c.HARD_CLAIM.finditer(reply)})
    instructions = (
        "Write a fresh JSON card. Name the dish by its ingredients or form. "
        "In the abstract describe what is present. Omit dietary adjectives, absence "
        "claims and certification words, including those in titles and ingredient names. "
        "For example, refer to salt simply as salt. Use at most four short sentences. "
        "Use empty aliases, explicit and inferred objects when uncertain. "
        + reason
        + "\nFinal source steps for reference:\n"
        + source["instructions"][-1000:]
    )
    turns = [
        {"role": "system", "content": c.SYSTEM},
        {"role": "user", "content": c.source_prompt(source) + "\n" + instructions},
    ]
    inputs = tokenizer.apply_chat_template(turns, tokenize=True, add_generation_prompt=True)
    if len(inputs) + c.MAX_NEW_TOKENS > model.config.max_position_embeddings:
        raise ValueError("Full correction input exceeds model context")
    banned = sorted(
        {
            tuple(tokenizer.encode(prefix + form, add_special_tokens=False))
            for word in forbidden
            for form in (word, word.capitalize(), word.upper())
            for prefix in ("", " ")
        }
    )
    batch = tokenizer.pad({"input_ids": [inputs]}, return_tensors="pt").to("cuda")
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    with torch.inference_mode():
        tokens = model.generate(
            **batch,
            do_sample=False,
            max_new_tokens=c.MAX_NEW_TOKENS,
            bad_words_ids=[list(ids) for ids in banned if ids] or None,
            pad_token_id=tokenizer.pad_token_id,
        )[0, len(inputs) :].tolist()
    eos = model.generation_config.eos_token_id
    eos_ids = {eos} if isinstance(eos, int) else set(eos)
    if not tokens or tokens[-1] not in eos_ids:
        raise ValueError("Correction hit the output cap")
    response = c.parse_reply(tokenizer.decode(tokens[:-1], skip_special_tokens=True))
    rejected = []
    card = c.make_card(source, response, rejected)
    return {
        "card": card,
        "attempts": previous["attempts"],
        "rejected_facets": rejected,
        "input_tokens": len(inputs),
        "output_tokens": len(tokens) - 1,
    }, {
        "rows": 1,
        "seconds": round(time.perf_counter() - start, 4),
        "max_memory_bytes": torch.cuda.max_memory_allocated(),
    }


def finish(args):
    sources = c.catalog_sources(c.read_json(args.snapshot))
    checkpoint = c.read_json(args.checkpoint)
    base = checkpoint["provenance"]
    if (
        c.digest(base) != checkpoint["compiler_sha256"]
        or c.sha256(Path(c.__file__)) != base["compiler_code_sha256"]
    ):
        raise ValueError("The original generation code or provenance changed")
    rows = dict(checkpoint["rows"])
    for source in sources:
        row = rows.get(str(source["recipe_id"]))
        if not row or (row.get("card") and row["card"]["source_sha256"] != c.digest(source)):
            raise ValueError("Missing primary generation attempt or changed source")
    targets = [
        (s, reason) for s in sources if (reason := correction_reason(s, rows[str(s["recipe_id"])]))
    ]
    if not targets:
        c.publish(sources, args.snapshot, checkpoint, args.output)
        return
    if c.sha256(args.generation_snapshot) != args.expected_generation_sha256:
        raise ValueError("Primary source snapshot checksum differs")
    original = {s["recipe_id"]: s for s in c.catalog_sources(c.read_json(args.generation_snapshot))}
    if any(original.get(s["recipe_id"]) != s for s in sources):
        raise ValueError("Primary source evidence changed before correction")
    for name, details in base["weights"].items():
        if c.sha256(args.model / name) != details["sha256"]:
            raise ValueError(f"Correction model checksum differs: {name}")
    provenance = {
        **base,
        "primary_compiler_sha256": checkpoint["compiler_sha256"],
        "correction_code_sha256": c.sha256(Path(__file__)),
        "correction_generation": "greedy, previous prohibited phrase token sequences blocked",
        "correction_recipe_ids": sorted(s["recipe_id"] for s, _ in targets),
        "primary_checkpoint_sha256": c.sha256(args.checkpoint),
    }
    signature = c.digest(provenance)
    if args.repaired.exists():
        checkpoint = c.read_json(args.repaired)
        if checkpoint["compiler_sha256"] != signature:
            raise ValueError("Correction checkpoint provenance differs")
    else:
        checkpoint.update(provenance=provenance, compiler_sha256=signature)
    torch, tokenizer, model = c.load_gpu(args.model)
    for source, reason in targets:
        key = str(source["recipe_id"])
        previous = checkpoint["rows"][key]
        if previous.get("correction_reason") == reason:
            continue
        record, measurement = retry_source(source, previous, reason, tokenizer, model, torch)
        record["correction_reason"] = reason
        resolve_flagged_card(source, record)
        record["still_flagged"] = correction_reason(source, record) is not None
        checkpoint["rows"][key] = record
        checkpoint["batches"].append(measurement)
        c.write_atomic(args.repaired, checkpoint)
        print(f"Validated correction for {key}", flush=True)
    c.publish(sources, args.snapshot, checkpoint, args.output)
    c.write_atomic(
        args.output / "correction-audit.json",
        {
            "primary_checkpoint_sha256": provenance["primary_checkpoint_sha256"],
            "cases": [
                {
                    "recipe_id": s["recipe_id"],
                    "reason": reason,
                    "first_card": rows[str(s["recipe_id"])].get("card"),
                    "original_rejected": "card" not in rows[str(s["recipe_id"])],
                    "still_flagged": checkpoint["rows"][str(s["recipe_id"])]["still_flagged"],
                    "editorial_source_steps": checkpoint["rows"][str(s["recipe_id"])].get(
                        "editorial_source_steps"
                    ),
                    "pre_editorial_abstract": checkpoint["rows"][str(s["recipe_id"])].get(
                        "pre_editorial_abstract"
                    ),
                }
                for s, reason in targets
            ],
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot", "generation-snapshot", "model", "checkpoint", "repaired", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--expected-generation-sha256", required=True)
    finish(parser.parse_args())
