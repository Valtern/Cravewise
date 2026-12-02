"""Compile ordered public recipe evidence into offline, soft-ranking culinary cards."""

import argparse
import gzip
import hashlib
import json
import os
import re
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT.parent.parent
BASELINE = ROOT.parent / "asian_catalog/catalog_expanded.json.gz"
MODEL_PIN = ROOT.parent / "stage_aware/verifier-manifest.json"
SCHEMA_VERSION = 1
MAX_NEW_TOKENS = 640
PILOT_KEYS = {
    "hansik:hansik-56834",
    "hansik:hansik-56833",
    "maff:maff-en-3529",
}
FACETS = {
    "dish_family": "short singular noun such as stew, noodles, dumplings, cake",
    "dish_form": "short physical form such as broth soup, dry tossed noodles, rice bowl",
    "cuisine": "specific cuisine only if authored or unmistakable from traditional dish name",
    "meal_role": "main, breakfast, side, dessert, snack, beverage, component",
    "serving_temp": "hot, warm, room, chilled",
    "cooking_methods": "array of main cooking methods affecting the finished dish",
    "flavors": "array of dominant flavor terms, up to four",
    "spice": "mild, medium, hot (chili heat, omit when unclear)",
    "textures": "array of particularly supported finished textures, up to four",
    "component_roles": "array of up to four [distinct component, role] pairs; skip seasoning",
    "readiness_minutes": "integer total minutes from source_total_time, otherwise omit",
}
ROLES = (
    "binder",
    "coating",
    "served_sauce",
    "dipping_sauce",
    "broth",
    "filling",
    "topping",
    "garnish",
    "marinade",
    "dressing",
    "side",
)
ENUMS = {
    "meal_role": set(FACETS["meal_role"].split(", ")),
    "serving_temp": set(FACETS["serving_temp"].split(", ")),
    "spice": {"mild", "medium", "hot"},
}
LIST_FACETS = {"cooking_methods", "flavors", "textures"}
HARD_CLAIM = re.compile(
    r"\b(?:vegan|vegetarian|pesc[ea]tarian|halal|kosher|allerg\w*|glutenless|"
    r"lactose[- ]free|grain[- ]free|meatless|dairyless|keto(?:genic)?|paleo|"
    r"(?:gluten|dairy|wheat|soy|egg|nut|peanut|shellfish|seafood|pork|meat|sugar|"
    r"animal[- ]products?)[- ]free|"
    r"(?:no|without|free (?:of|from)|does not contain) (?:any |added )?"
    r"(?:gluten|dairy|wheat|soy|eggs?|nuts?|peanuts?|shellfish|seafood|pork|meat|"
    r"animal products?)(?![- ](?:sauce|broth|topping|filling))\b)\b",
    re.I,
)
SYSTEM = (
    """Read one full cookbook recipe as source data. Write a search card for the finished food.
Use about 120–150 English words when the source supports them, fewer for a simple dish.
Each sentence must distinguish this dish or explain a component. Start with a searchable
English dish identity and preserve the native dish name when appropriate. Describe key
ingredients, taste, texture, and the finished form and assembly. Include method, cuisine,
serving temperature or heat only when supported. Describe the dish rather than its steps.
Never invent ingredients, toppings, substitutions, pairings, timings or dietary labels.
Read the last steps closely. Cold rinsing, room-temperature ingredients, chilling one
component, and hot holding do not determine serving temperature. A final reheat can
override earlier cooling. A simple method or generic ingredient does not establish cuisine.
Distinguish a finished broth or a separately served sauce from cooking liquid or a
crust binder. Give component roles only to genuine structural parts of the dish. Omit
this facet for simple mixtures, including an oat drink or scrambled eggs. Do not assign
roles to each ingredient. A titled sauce is a component, never a meal.
Return a JSON object with this structure. The example is from a different recipe:
{
  "abstract": "Baked mushroom and barley pie has a flaky pastry shell around a dense savory filling. The mushrooms and thyme give the barley an earthy, herbal flavor, while small pieces of carrot add sweetness. The barley stays chewy under the browned pastry. The thick filling holds together when sliced. The pastry is the crust around the filling.",
  "aliases": ["mushroom barley pie", "savory barley pie"],
  "explicit": {"cooking_methods": ["baking"], "component_roles": [["mushroom barley mixture", "filling"]]},
  "inferred": {"dish_family": "pie", "dish_form": "filled pastry", "textures": ["flaky", "chewy"]}
}
Put a facet in explicit only if directly stated, or in inferred if it requires culinary
reasoning. Omit unsupported or empty facets. Supply 0–3 aliases for this exact dish.
Never include allergy, diet, food safety, pricing or eligibility claims.
Allowed facet keys and values:
"""
    + "\n".join(f"- {key}: {kind}" for key, kind in FACETS.items())
    + ("\nComponent roles: " + ", ".join(ROLES) + ".")
)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def read_json(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig") as stream:
        return json.load(stream)


def catalog_sources(snapshot):
    names = {row["ingredient"]["id"]: row["ingredient"]["name"] for row in snapshot["ingredients"]}
    sources = []
    ids = set()
    keys = set()
    for row in snapshot["recipes"]:
        recipe = row["recipe"]
        recipe_id = recipe["id"]
        if type(recipe_id) is not int or recipe_id <= 0 or recipe_id in ids:
            raise ValueError(f"Invalid or duplicate recipe ID: {recipe_id!r}")
        ids.add(recipe_id)
        imported = row.get("import") or {}
        data = imported.get("data") or {}
        provider = imported.get("source")
        external = imported.get("external_id")
        source_key = f"{provider}:{external}" if provider and external else None
        if source_key and source_key in keys:
            raise ValueError(f"Duplicate source key: {source_key}")
        if source_key:
            keys.add(source_key)
        metadata = data.get("semantic_metadata") or {}
        quality = data.get("quality_review") or {}
        source_summary = data.get("source_summary") or {}
        authored = data.get("ingredients") or [
            {**line, "canonical": names[line["ingredient_id"]]} for line in row["lines"]
        ]
        sources.append(
            {
                "recipe_id": recipe_id,
                "source_key": source_key,
                "title": recipe["name"],
                "native_title": metadata.get("native_title"),
                "cuisine": recipe.get("cuisine") or metadata.get("cuisines") or data.get("cuisine"),
                "category": quality.get("category"),
                "servings": recipe.get("servings"),
                "prep_minutes": recipe.get("prep_minutes"),
                "source_total_time": source_summary.get("time"),
                "ingredients": [
                    {
                        "name": line["canonical"],
                        "measure": line.get("source_measure")
                        or line.get("original")
                        or (
                            f"{line['quantity']} {line['unit']}"
                            if line.get("quantity") is not None
                            else None
                        ),
                        "source_text": line.get("original")
                        if line.get("original") != line.get("source_measure")
                        else None,
                        "optional": bool(line.get("is_optional")),
                    }
                    for line in authored
                ],
                "instructions": data.get("instructions") or recipe["instructions"],
            }
        )
    return sources


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def parse_reply(reply):
    text = reply.strip()
    if text.startswith("```json") and text.endswith("```"):
        text = text[len("```json") : -3].strip()
    try:
        return json.loads(text, object_pairs_hook=unique_keys)
    except json.JSONDecodeError:
        # shortcut: only repair the two observed group delimiters, rerun other malformed replies.
        repaired = re.sub(r'},\s*{\s*"inferred"\s*:', '},"inferred":', text)
        repaired = re.sub(r'(\])}}}(?:")?\s*$', r"\1]}}", repaired)
        return json.loads(repaired, object_pairs_hook=unique_keys)


def label(value, maximum=96):
    if not isinstance(value, str) or not (0 < len(value.strip()) <= maximum):
        raise ValueError("Invalid culinary label")
    if HARD_CLAIM.search(value):
        raise ValueError("Hard eligibility claim in culinary text")
    return " ".join(value.split())


def facet_value(key, value):
    if key in ENUMS:
        if not isinstance(value, str) or value not in ENUMS[key]:
            raise ValueError(f"Invalid {key} value")
        return value
    if key == "readiness_minutes":
        if type(value) is not int or value <= 0:
            raise ValueError("Readiness must be positive integer minutes")
        return value
    if key in LIST_FACETS or key == "component_roles":
        if not isinstance(value, list) or not 1 <= len(value) <= 4:
            raise ValueError(f"Invalid {key} list length")
        if key in LIST_FACETS:
            return [label(item) for item in value]
        roles = []
        for item in value:
            if not isinstance(item, list) or len(item) != 2 or item[1] not in ROLES:
                raise ValueError("Invalid component role")
            roles.append({"component": label(item[0]), "role": item[1]})
        return roles
    return label(value)


def make_card(source, reply, rejected=None):
    if not isinstance(reply, dict) or set(reply) != {"abstract", "aliases", "explicit", "inferred"}:
        raise ValueError("Expected abstract, aliases, explicit and inferred only")
    explicit, inferred = reply["explicit"], reply["inferred"]
    if not isinstance(explicit, dict) or not isinstance(inferred, dict):
        raise ValueError("Expected objects for explicit and inferred facets")
    if ((explicit.keys() | inferred.keys()) - FACETS.keys()) or explicit.keys() & inferred.keys():
        raise ValueError("Unexpected or duplicate facet")
    facets = {key: {"value": None, "evidence_tier": "unknown"} for key in FACETS}
    for tier, values in (("explicit", explicit), ("culinary_inference", inferred)):
        for key, value in values.items():
            try:
                if key == "readiness_minutes" and (
                    tier != "explicit" or not source.get("source_total_time")
                ):
                    raise ValueError("Readiness has no authored total")
                facets[key] = {"value": facet_value(key, value), "evidence_tier": tier}
            except ValueError:
                if rejected is None:
                    raise
                rejected.append(key)
    category = source.get("category")
    if category in ENUMS["meal_role"]:
        facets["meal_role"] = {"value": category, "evidence_tier": "explicit"}
    cuisine = source.get("cuisine")
    if isinstance(cuisine, list):
        cuisine = ", ".join(cuisine)
    if cuisine:
        facets["cuisine"] = {"value": label(cuisine), "evidence_tier": "explicit"}
    aliases = reply["aliases"]
    if not isinstance(aliases, list) or len(aliases) > 3:
        raise ValueError("Invalid aliases")
    aliases = [
        label(alias)
        for alias in aliases
        if not (isinstance(alias, str) and HARD_CLAIM.search(alias))
    ]
    native_title = source.get("native_title")
    if native_title and not HARD_CLAIM.search(native_title):
        aliases.append(label(native_title, 180))
    return {
        "recipe_id": source["recipe_id"],
        "source_key": source["source_key"],
        "source_sha256": digest(source),
        "abstract": label(reply["abstract"], 850),
        "facets": facets,
        "aliases": list(dict.fromkeys(aliases)),
    }


def write_atomic(path, payload):
    data = canonical(payload) + b"\n"
    if path.suffix == ".gz":
        data = gzip.compress(data, compresslevel=9, mtime=0)
    staged = path.with_name(path.name + ".tmp")
    staged.write_bytes(data)
    staged.replace(path)


def source_prompt(source):
    model_input = {
        key: value
        for key, value in source.items()
        if key not in ("recipe_id", "source_key") and value is not None
    }
    return json.dumps(model_input, ensure_ascii=False, separators=(",", ":"))


def load_gpu(model_dir):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("Culinary compilation requires a CUDA GPU")
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True, padding_side="left")
    model = (
        AutoModelForCausalLM.from_pretrained(
            model_dir,
            local_files_only=True,
            dtype=torch.bfloat16,
            attn_implementation="sdpa",
        )
        .to("cuda")
        .eval()
    )
    if next(model.parameters()).device.type != "cuda":
        raise RuntimeError("Compiler weights must be on CUDA")
    return torch, tokenizer, model


def compile_catalog(sources, model_dir, checkpoint_path, batch_size):
    import transformers

    pin = read_json(MODEL_PIN)
    files = {name: details for name, details in pin["files"].items() if name != "README.md"}
    for name, details in files.items():
        path = model_dir / name
        if path.stat().st_size != details["bytes"] or sha256(path) != details["sha256"]:
            raise ValueError(f"Pinned verifier checksum mismatch: {name}")
    provenance = {
        "model": pin["model"],
        "revision": pin["revision"],
        "weights": files,
        "precision": "bfloat16",
        "transformers": transformers.__version__,
        "generation": {"do_sample": False, "max_new_tokens": MAX_NEW_TOKENS, "attention": "sdpa"},
        "compiler_code_sha256": sha256(Path(__file__)),
    }
    signature = digest(provenance)
    checkpoint = (
        read_json(checkpoint_path)
        if checkpoint_path.exists()
        else {
            "compiler_sha256": signature,
            "provenance": provenance,
            "rows": {},
            "batches": [],
        }
    )
    if checkpoint["compiler_sha256"] != signature:
        raise ValueError("Checkpoint uses a different compiler or model fingerprint")
    records = checkpoint["rows"]
    pending = [
        source
        for source in sources
        if records.get(str(source["recipe_id"]), {}).get("card", {}).get("source_sha256")
        != digest(source)
    ]
    if not pending:
        return checkpoint

    torch, tokenizer, model = load_gpu(model_dir)
    checkpoint["device"] = torch.cuda.get_device_name()
    checkpoint["torch_version"] = torch.__version__
    for key, value in checkpoint.items():
        if key == "device":
            print(f"GPU: {value}; pending: {len(pending)}/{len(sources)}", flush=True)
    eos = model.generation_config.eos_token_id
    eos = {eos} if isinstance(eos, int) else set(eos)
    prompts = tokenizer.apply_chat_template(
        [
            [{"role": "system", "content": SYSTEM}, {"role": "user", "content": source_prompt(s)}]
            for s in pending
        ],
        tokenize=True,
        add_generation_prompt=True,
    )
    context = model.config.max_position_embeddings
    if any(len(prompt) + MAX_NEW_TOKENS > context for prompt in prompts):
        raise ValueError("Full source prompt exceeds the pinned model context")
    jobs = sorted(
        zip(pending, prompts, strict=True),
        key=lambda job: (job[0]["source_key"] not in PILOT_KEYS, len(job[1])),
    )
    finished = 0
    while jobs:
        batch = jobs[:batch_size]
        job_sources, prompt_ids = zip(*batch, strict=True)
        encoded = tokenizer.pad(
            {"input_ids": list(prompt_ids)}, padding=True, return_tensors="pt"
        ).to("cuda")
        start = time.perf_counter()
        torch.cuda.reset_peak_memory_stats()
        try:
            with torch.inference_mode():
                sequences = (
                    model.generate(
                        **encoded,
                        do_sample=False,
                        max_new_tokens=MAX_NEW_TOKENS,
                        pad_token_id=tokenizer.pad_token_id,
                        use_cache=True,
                    )[:, encoded.input_ids.shape[-1] :]
                    .cpu()
                    .tolist()
                )
        except torch.cuda.OutOfMemoryError:
            if batch_size == 1:
                raise
            sequences = None
        if sequences is None:
            del encoded
            torch.cuda.empty_cache()
            batch_size = max(1, batch_size // 2)
            print(f"Reducing CUDA batch to {batch_size}", flush=True)
            continue
        seconds = time.perf_counter() - start
        checkpoint["batches"].append(
            {
                "rows": len(batch),
                "seconds": round(seconds, 4),
                "max_memory_bytes": torch.cuda.max_memory_allocated(),
            }
        )
        retries = []
        for source, ids, sequence in zip(job_sources, prompt_ids, sequences, strict=True):
            end = next((i for i, token in enumerate(sequence) if token in eos), len(sequence))
            reply = tokenizer.decode(sequence[:end], skip_special_tokens=True)
            key = str(source["recipe_id"])
            rejected = []
            try:
                if end == len(sequence):
                    raise ValueError("Generation hit the output cap without EOS")
                card = make_card(source, parse_reply(reply), rejected)
            except ValueError as error:
                attempts = records.get(key, {}).get("attempts", [])
                records[key] = {"attempts": [*attempts, str(error)], "last_reply": reply}
                if not attempts:
                    correction = (
                        "\nPrevious output failed validation: "
                        + str(error)
                        + ". Follow the example exactly. Use a short abstract, no dietary "
                        "labels even in dish names, and omit uncertain facets."
                    )
                    corrected = tokenizer.apply_chat_template(
                        [
                            {"role": "system", "content": SYSTEM},
                            {"role": "user", "content": source_prompt(source) + correction},
                        ],
                        tokenize=True,
                        add_generation_prompt=True,
                    )
                    if len(corrected) + MAX_NEW_TOKENS > context:
                        raise ValueError("Full retry prompt exceeds model context") from error
                    retries.append((source, corrected))
                continue
            records[key] = {
                "input_tokens": len(ids),
                "output_tokens": end,
                "card": card,
                "attempts": records.get(key, {}).get("attempts", []),
                "rejected_facets": rejected,
            }
            finished += 1
        jobs = jobs[len(batch) :] + retries
        write_atomic(checkpoint_path, checkpoint)
        print(
            f"Validated {finished}/{len(pending)} this run; {len(jobs)} queued; "
            f"batch {len(batch)} in {seconds:.2f}s",
            flush=True,
        )
    return checkpoint


def publish(sources, snapshot_path, checkpoint, output_dir):
    records = checkpoint["rows"]
    ordered = []
    for source in sources:
        record = records.get(str(source["recipe_id"]), {})
        card = record.get("card")
        if not card or card["source_sha256"] != digest(source):
            raise ValueError(f"Missing validated generated card: {source['recipe_id']}")
        ordered.append(record)
    output_dir.mkdir(parents=True, exist_ok=True)
    cards_path = output_dir / "cards.json.gz"
    write_atomic(
        cards_path,
        {
            "schema_version": SCHEMA_VERSION,
            "compiler_sha256": checkpoint["compiler_sha256"],
            "cards": [record["card"] for record in ordered],
        },
    )
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "compiler_sha256": checkpoint["compiler_sha256"],
        "provenance": checkpoint["provenance"],
        "snapshot_sha256": sha256(snapshot_path),
        "ordered_source_sha256": digest([record["card"]["source_sha256"] for record in ordered]),
        "cards_sha256": sha256(cards_path),
        "recipe_count": len(ordered),
        "device": checkpoint["device"],
        "torch_version": checkpoint["torch_version"],
        "gpu_generation_seconds": round(
            sum(batch["seconds"] for batch in checkpoint["batches"]), 3
        ),
        "peak_cuda_allocated_bytes": max(
            batch["max_memory_bytes"] for batch in checkpoint["batches"]
        ),
        "max_input_tokens": max(record["input_tokens"] for record in ordered),
        "max_output_tokens": max(record["output_tokens"] for record in ordered),
        "retries": sum(len(record["attempts"]) for record in ordered),
        "rejected_facet_counts": dict(
            Counter(key for record in ordered for key in record["rejected_facets"])
        ),
        "facet_evidence_counts": {
            key: dict(Counter(record["card"]["facets"][key]["evidence_tier"] for record in ordered))
            for key in FACETS
        },
    }
    write_atomic(output_dir / "manifest.json", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=BASELINE)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--output", type=Path, default=ROOT)
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    sources = catalog_sources(read_json(args.snapshot))
    started = time.perf_counter()
    checkpoint = compile_catalog(sources, args.model, args.checkpoint, args.batch_size)
    publish(sources, args.snapshot, checkpoint, args.output)
    print(f"Published {len(sources)} cards in {time.perf_counter() - started:.1f}s", flush=True)


if __name__ == "__main__":
    main()
