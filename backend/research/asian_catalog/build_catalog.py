"""Freeze a bounded reviewed addition; rebuild outputs without network or models."""

import argparse
import collections
import gzip
import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from app.data.ingestion.parsers import digest
from research.asian_catalog.format_methods import hansik_method, howtocook_method

HERE = Path(__file__).parent
DATA = HERE.parents[1] / "app/data"
POLICY = "asian-reviewed-addition-v1"
FIELDS = ("default_unit", "known_constituent_tags", "uncertain_restrictions", "animal_constituents")
CRITICAL = {
    "source_form_lost",
    "animal_product_vs_species",
    "grain_composition_uncertainty",
    "unspecified_animal_origin_restrictions",
    "unspecified_prepared_component_composition",
    "prepared_kimchi_composition_review",
    "unknown_sprout_species_composition",
    "alternative_must_not_become_canonical_food",
    "prepared_sauce_positive_constituent_evidence",
}


def read(path):
    return json.loads(path.read_text("utf-8"))


def write(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    path.write_bytes(gzip.compress(raw, mtime=0) if path.suffix == ".gz" else raw)


def freeze(root: Path):
    """Consume saved source/CLI reviews, never dispatch a new model call."""
    paths = []

    def evidence(relative):
        path = root / relative
        paths.append(path)
        return read(path)

    source = evidence("asian-ingredient-mapping-input.json")
    chinese_source = evidence("china-mapping-input.json")
    canonical = {r["name"]: r for r in source["canonical_food_vocabulary"]}
    original_names = set(canonical)
    maps = {}
    first = evidence("asian-mapping-cli/batch-00.recovered.json")["result"]["mappings"]
    for row in first:
        maps[row["variant_id"]] = row
    for directory in ("asian-mapping-cli/v2", "china-mapping-cli/v1"):
        for path in sorted((root / directory).glob("*.validated.json")):
            paths.append(path)
            for row in read(path)["mappings"]:
                if row["variant_id"] in maps:
                    raise ValueError("Duplicate first-pass mapping")
                maps[row["variant_id"]] = row
    assert len(maps) == 3330
    definitions, profiles = {}, collections.defaultdict(set)
    for row in maps.values():
        if row["decision"] == "propose_new":
            profiles[row["target_name"]].add(
                json.dumps({k: row.get(k, []) for k in FIELDS}, sort_keys=True)
            )
    for name, options in profiles.items():
        if len(options) == 1:
            definitions[name] = json.loads(next(iter(options)))
    reviews = [
        evidence(
            "asian-mapping-cli/adjudication-gemini-v2/batch-00.complete-final-offline-validated.json"
        )["result"]
    ]
    for path in sorted(
        (root / "asian-mapping-cli/adjudication-gemini-v3-small").glob("*.validated.json")
    ):
        paths.append(path)
        reviews.append(read(path))
    for review in reviews:
        for resolution in review["canonical_resolutions"]:
            if resolution["decision"] == "propose_new":
                definitions[resolution["target_name"]] = resolution["metadata"]
        maps.update({r["variant_id"]: r for r in review["expanded_variant_decisions"]})
    # A generic stock powder's brand is unspecified. Preserve observed product
    # variation instead of accepting a proposed chicken-only absence inference.
    if "chicken stock seasoning" in definitions:
        definitions["chicken stock seasoning"]["uncertain_restrictions"] = [
            "beef",
            "dairy",
            "gluten",
            "pork",
            "soy",
        ]
    audit = evidence("asian-mapping-cli/native-audit-for-cli.json")
    blocked_ids, blocked_targets = set(), set()
    for case in audit["cases"]:
        if case["kind"] in CRITICAL:
            blocked_ids.update(case["affected_variant_ids"])
            blocked_targets.update(case["target_names_under_review"])
    for name, metadata in definitions.items():
        if name in canonical:
            raise ValueError("New identity overwrites existing vocabulary")
        canonical[name] = {
            "name": name,
            "unit": metadata["default_unit"],
            "known_constituent_tags": metadata["known_constituent_tags"],
            "uncertain_restrictions": metadata["uncertain_restrictions"],
            "animal_constituents": metadata["animal_constituents"],
        }
    join = {
        (o["source_id"], o["ingredient_row_index"]): v["variant_id"]
        for g in source["deduplicated_source_expression_groups"]
        for v in g["literal_variants"]
        for o in v["occurrences"]
    }
    variant_sources = {
        v["variant_id"]: v
        for s in (source, chinese_source)
        for g in s["deduplicated_source_expression_groups"]
        for v in g["literal_variants"]
    }
    native = evidence("japan-source/review/native-metadata-and-measures.public.json")
    headings = {r["external_id"]: r for r in native["native_metadata"]}
    volumes = {(r["external_id"], r["ingredient_row_index"]): r for r in native["volume_proposals"]}
    japan = evidence("japan-source/review/accepted-candidates.json")["recipes"]
    korea = evidence("korea-source/identity-ready-candidates.json")
    china = evidence("china-source/translation/viable-candidates.public.json")["candidates"]
    selections = {
        r["public_id"]: r
        for r in evidence("china-source/translation/ingredient-selection-review.public.json")[
            "recipes"
        ]
    }
    evidence("china-source/translation/ingredient-selection-root-overlay.public.json")
    baseline = json.loads(
        gzip.decompress((HERE.parent / "semantic_upgrade/catalog_start.json.gz").read_bytes())
    )
    titles = {" ".join(r["recipe"]["name"].casefold().split()) for r in baseline["recipes"]}
    records, decisions = [], []

    def ingredient(vid, raw, quantity, unit, measure, optional=False):
        mapping = maps[vid]
        name = mapping["target_name"]
        if (
            vid in blocked_ids
            or name in blocked_targets
            or name not in canonical
            or mapping["decision"] == "unresolved"
        ):
            raise ValueError("Unresolved identity/form or unfinished material composition review")
        meta = canonical[name]
        if quantity is not None:
            try:
                number = Decimal(str(quantity))
                if (
                    not number.is_finite()
                    or number <= 0
                    or number != number.quantize(Decimal(".001"))
                ):
                    quantity = None
            except InvalidOperation:
                quantity = None
        if unit not in {"g", "ml", "piece"}:
            quantity, unit = None, meta["unit"]
        animals = set(mapping.get("animal_constituents", [])) | set(
            meta.get("animal_constituents", [])
        )
        if name == "honey":
            animals.add("honey")
        return {
            "canonical": name,
            "original": raw,
            "quantity": str(quantity) if quantity is not None else None,
            "unit": unit,
            "source_measure": measure or raw,
            "is_optional": optional,
            "quantity_policy": "source-measure-pantry-required"
            if quantity is None
            else "source-exact-v1",
            "known_constituent_tags": sorted(
                set(mapping["known_constituent_tags"]) | set(meta["known_constituent_tags"])
            ),
            "uncertain_restrictions": sorted(
                set(mapping["uncertain_restrictions"]) | set(meta["uncertain_restrictions"])
            ),
            "animal_constituents": sorted(animals),
            "identity_review": mapping,
            "literal_source_evidence": variant_sources[vid],
        }

    def accept(
        c, source_name, rows, instructions, servings, category, native_name, license_, fetched
    ):
        name = c["name"]
        title = " ".join(name.casefold().split())
        if title in titles:
            raise ValueError("Existing or repeated exact title requires separate duplicate review")
        if not rows or not instructions.strip():
            raise ValueError("Missing ingredients or cooking actions")
        # Multiple references are retained with unknown total rather than
        # silently summing a source total and a cooking-stage allocation.
        by_name = collections.defaultdict(list)
        for row in rows:
            by_name[row["canonical"]].append(row)
        merged = []
        for food, parts in sorted(by_name.items()):
            row = dict(parts[0])
            if len(parts) > 1:
                row.update(
                    quantity=None,
                    unit=canonical[food]["unit"],
                    source_measure="; ".join(p["source_measure"] for p in parts),
                    quantity_policy="source-measure-pantry-required",
                    quantity_requires_manual_review=True,
                    source_occurrences=parts,
                )
            for field in (
                "known_constituent_tags",
                "uncertain_restrictions",
                "animal_constituents",
            ):
                row[field] = sorted({v for p in parts for v in p[field]})
            row["is_optional"] = all(p["is_optional"] for p in parts)
            merged.append(row)
        tags = sorted({v for row in merged for v in row["known_constituent_tags"]})
        uncertainty = sorted({v for row in merged for v in row["uncertain_restrictions"]})
        data = {
            "source": source_name,
            "external_id": c["external_id"],
            "name": name,
            "source_url": c["source_url"],
            "revision_url": c["source_url"],
            "revision_id": c.get("revision_id", c.get("raw_sha256")),
            "fetched_at": fetched,
            "cuisine": {"maff": "Japanese", "hansik": "Korean", "howtocook": "Chinese"}[
                source_name
            ],
            "semantic_metadata": {
                "native_title": native_name,
                "cuisines": [
                    {"maff": "Japanese", "hansik": "Korean", "howtocook": "Chinese"}[source_name]
                ],
            },
            "instructions": instructions,
            "ingredients": merged,
            "issues": [],
            "license": license_,
            "original_source": c,
            "normalization_policy": POLICY,
            "preparation_note": (
                "Amounts cover the source batch. Unknown quantities and prices remain explicit. "
                "Follow all cooking, resting and chilling times in the source method."
            ),
        }
        data["content_hash"] = digest(data)
        review = {
            "source": source_name,
            "external_id": c["external_id"],
            "content_hash": data["content_hash"],
            "servings": servings,
            "prep_minutes": c.get("prep_minutes"),
            "tags": tags,
            "uncertain_restrictions": uncertainty,
            "restrictions_reviewed": True,
            "rights_reviewed": True,
            "rights_review_note": "Published source license/policy and attribution recorded at "
            + license_["url"]
            + "; no separate permission investigation or blanket third-party clearance claim.",
        }
        records.append({"data": data, "review": review, "category": category})
        titles.add(title)

    for c in japan + korea:
        source_name = c["source"]
        try:
            rows = []
            for n, raw in enumerate(c["ingredients"]):
                vid = join[c["external_id"], n]
                quantity, unit = raw.get("quantity"), raw.get("unit")
                proposal = volumes.get((c["external_id"], n)) if source_name == "maff" else None
                if (
                    proposal
                    and quantity is None
                    and maps[vid]["target_name"] in canonical
                    and canonical[maps[vid]["target_name"]]["unit"] == "ml"
                ):
                    quantity, unit = proposal["proposed_quantity_ml"], "ml"
                row = ingredient(
                    vid,
                    raw["original"],
                    quantity,
                    unit,
                    raw.get("source_measure", raw.get("measure", raw["original"])),
                )
                if proposal and quantity == proposal["proposed_quantity_ml"]:
                    row["exact_volume_conversion"] = proposal
                rows.append(row)
            if source_name == "maff":
                head = headings[c["external_id"]]
                servings = head["serving_heading"]["exact_person_count_explicit_in_heading"]
                accept(
                    c,
                    source_name,
                    rows,
                    c["instructions"],
                    servings,
                    c["quality_review"]["category"],
                    head["native_title"]["text"],
                    c["license"],
                    c["fetched_at"],
                )
            else:
                lic = {
                    "name": c["license"]["label"],
                    "url": c["license"]["url"],
                    "attribution": c["author"] + "; INTERNATIONAL KOREAN MENU GUIDE700",
                    "changes": (
                        "Authored preparation/cooking actions numbered; tips separate; "
                        "original measures and publisher text retained. No images copied."
                    ),
                }
                acquired = evidence("korea-source/hansik-manifest.json")["acquired_at_utc"]
                accept(
                    c,
                    source_name,
                    rows,
                    hansik_method(c["method_sections"]),
                    c["servings"],
                    {"main_dish": "main", "side_dish": "side"}.get(c["category"], c["category"]),
                    c["native_name"],
                    lic,
                    acquired,
                )
            decisions.append(
                {"source": source_name, "external_id": c["external_id"], "status": "accepted"}
            )
        except ValueError as error:
            decisions.append(
                {
                    "source": source_name,
                    "external_id": c["external_id"],
                    "status": "held",
                    "reason": str(error),
                }
            )
    captured = evidence("china-source/source-manifest.json")["generated_at"]
    for candidate in china:
        source_record, translation = candidate["source"], candidate["reviewed_translation"]
        selection = selections[candidate["public_id"]]
        try:
            if selection["unresolved_source_blockers"]:
                raise ValueError("Source ingredient/component/amount scope remains unresolved")
            rows = [
                ingredient(
                    r["mapping_variant_id"],
                    r["original_source"],
                    r["exact_quantity_candidate"],
                    r["unit_candidate"],
                    r["original_source"],
                    r["optional"],
                )
                for r in selection["occurrence_decisions"]
                if r["decision"] in {"ACTIVE", "PROCESS_MEDIUM"}
            ]
            c = {
                **source_record,
                "name": translation["name_en"],
                "reviewed_translation": translation,
                "source_occurrence_review": selection,
                "translation_provenance": candidate["translation_provenance"],
                "culinary_review": candidate["review"],
            }
            lic = {
                "name": "Unlicense (pinned HowToCook repository)",
                "url": source_record["license_url"],
                "attribution": source_record["author"],
                "history_url": source_record["author_evidence_url"],
                "changes": (
                    "Source-bound AI English translation; main actions numbered and nested "
                    "actions retained; native original and review preserved. No images copied."
                ),
            }
            accept(
                c,
                "howtocook",
                rows,
                howtocook_method(translation["method_groups"], translation["notes_en"]),
                translation["servings"]["exact"],
                source_record["category_suggestion"],
                source_record["name_original"],
                lic,
                captured,
            )
            decisions.append(
                {"source": "howtocook", "external_id": c["external_id"], "status": "accepted"}
            )
        except ValueError as error:
            decisions.append(
                {
                    "source": "howtocook",
                    "external_id": source_record["external_id"],
                    "status": "held",
                    "reason": str(error),
                }
            )
    used = {r["canonical"] for record in records for r in record["data"]["ingredients"]}
    additions = [
        {
            "name": name,
            "unit": canonical[name]["unit"],
            "tags": canonical[name]["known_constituent_tags"],
            "uncertain_restrictions": canonical[name]["uncertain_restrictions"],
            "animal_constituents": canonical[name].get("animal_constituents", []),
        }
        for name in sorted(used - original_names)
    ]
    return {
        "policy": POLICY,
        "records": records,
        "new_ingredients": additions,
        "decisions": decisions,
        "input_sha256": {
            str(path.relative_to(root)).replace("\\", "/"): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in sorted(set(paths))
        },
    }


def build(inputs):
    records = [{"data": r["data"], "review": r["review"]} for r in inputs["records"]]
    quality = [
        {
            "source": r["data"]["source"],
            "external_id": r["data"]["external_id"],
            "name": r["data"]["name"],
            "content_hash": r["data"]["content_hash"],
            "category": r["category"],
            "reason": (
                "Source-complete Asian preparation; source and ingredient identities "
                "reviewed offline; unresolved candidates held separately."
            ),
        }
        for r in inputs["records"]
    ]
    return (
        {"policy": POLICY, "recipes": records},
        inputs["new_ingredients"],
        {"policy": "recipe-quality-v1", "decisions": quality},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--research-root", type=Path, help="Freeze saved source/CLI handoffs, no new calls"
    )
    args = parser.parse_args()
    inputs_path = HERE / "review_inputs.json.gz"
    if args.research_root:
        write(inputs_path, freeze(args.research_root))
    inputs = json.loads(gzip.decompress(inputs_path.read_bytes()))
    bundle, additions, quality = build(inputs)
    write(DATA / "asian_catalog.json.gz", bundle)
    write(DATA / "asian_ingredients.json", additions)
    write(DATA / "asian_quality_reviews.json", quality)
    print(
        json.dumps(
            {
                "recipes": len(bundle["recipes"]),
                "new_ingredients": len(additions),
                "sources": dict(
                    collections.Counter(r["data"]["source"] for r in bundle["recipes"])
                ),
            }
        )
    )
