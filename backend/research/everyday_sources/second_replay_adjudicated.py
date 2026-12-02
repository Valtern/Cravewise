"""Apply the audited source overlay and verify the exact 1,085-recipe replay offline."""

import argparse
import gzip
import hashlib
import json
import re
import unicodedata
from collections import Counter
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_session
from app.core.settings import Settings
from app.data.ingestion.parsers import digest
from app.data.ingestion.wikibooks import plain
from app.main import create_app
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services import semantic, source_evidence
from app.services.recommendations import evaluate_recipe
from research.culinary_cards.catalog_replay import meal_counts, seed_public
from research.culinary_cards.verify_delivery import verify_sources
from research.everyday_sources import second_replay
from research.everyday_sources import second_replay_v2 as v2
from research.everyday_sources import second_replay_v3 as v3
from research.phase1.snapshot import candidates, encoded, load

HERE = Path(__file__).resolve().parent
OVERLAY = HERE / "second-adjudication-overlay.json"
VERSION = "everyday-source-coverage-second-adjudicated-v4"
LEGACY = HERE / "final-1085-catalog.json.gz"
LEGACY_PINS = {
    LEGACY: "7cc8f8316c5c7266c678681dd08edf08a0f841e472287571e18d0aa98721a130",
    HERE / "final-1085-feasibility.json": (
        "6f37f40949fcf10f633e9a52e3f9b0c4e6141f787654ea268d945587a9bc6578"
    ),
    Path(v3.__file__): "8db0f6b4640c456fe28d7ed17225ff46a90ed426980a6cbacc18283f1684771b",
}
V3_DERIVED_PINS = {
    "bundle": "c9ceda026189ad7529b636dfd2dc74742ee35c86c1d446514cbc32b2440b6161",
    "evidence": "027de641c6c99ab43dea0410aecb116ed86cc884c230073fc9ac6a1ac2cafea0",
    "ledger": "657f8b878351d40530871695f899d61f97ae81a2dbd117c33edfe1c793c71c5b",
}
FIELDS = {"source_measure", "quantity", "unit", "quantity_policy"}
SCREENS = {
    "optional_or_conditional": re.compile(
        r"\b(?:option(?:al(?:ly)?)?|omit\w*|if (?:desired|preferred|using|needed|available|"
        r"you (?:want|like|prefer|have|wish))|as desired|\bmay (?:add|use)\b|"
        r"(?:can|could) add|to taste|for garnish|for serving|to serve|"
        r"facultati\w*|opcional|opzionale|a gusto|au goût|wahlweise)\b|"
        r"可选|可選|可省|可不|不喜|不放|不加|装饰|裝飾|跳过|酌情|可额外|可適|"
        r"有洋葱|如果|若加|再放|适量|適量|口味|お好み|任意|선택|기호",
        re.I,
    ),
    "alternative": re.compile(
        r"\b(?:or|and/or|instead|alternat\w*|substitut\w*|either|your choice|"
        r"(?:your )?favou?rite|preferably|e\.g\.|such as|in place of)\b|"
        r"或|替代|可用|換成|改用|任选|任選|最佳|可以用|也可|および|または|대신|"
        r"(?<![\d\s])[/／](?![\d\s])",
        re.I,
    ),
}
MEASURE = re.compile(
    r"(?:\d+(?:[.,]\d+)?(?:\s*[/⁄]\s*\d+)?[¼½¾⅐-⅞]?|[¼½¾⅐-⅞])\s*"
    r"(?:fluid ounces?|fl\.?\s*oz|kilograms?|kg|grams?|g|pounds?|lbs?\.?|ounces?|oz\.?|"
    r"millilit(?:er|re)s?|ml|cl|dl|lit(?:er|re)s?|l|cups?|tablespoons?|tbsp\.?|"
    r"teaspoons?|tsp\.?|quarts?|pints?|gallons?|毫升|公[升克斤]|千克|公斤|克|斤|两|"
    r"汤匙|茶匙|勺|碗|升|个|颗|根|瓣|片|只|条|罐|盒|瓶|袋|块|朵)(?![A-Za-z])",
    re.I,
)
METRIC = re.compile(
    r"(?<![\d./])((?:\d+(?:,\d{3})*(?:\.\d+)?\s*)?[¼½¾⅐-⅞]|"
    r"\d+(?:,\d{3})*(?:\.\d+)?)\s*"
    r"(kilograms?|kg|grams?|g|millilit(?:er|re)s?|ml|lit(?:er|re)s?|l|毫升|千克|"
    r"公斤|克|升)(?![A-Za-z])",
    re.I,
)


def row_key(row):
    return *v2.record_key(row), row["source_locator"], row["canonical"]


def metric_amount(token):
    token = token.replace(",", "").strip()
    if token[-1] in "¼½¾⅐⅑⅒⅓⅔⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞":
        return Decimal(token[:-1].strip() or 0) + Decimal(str(unicodedata.numeric(token[-1])))
    return Decimal(token)


def screen(item, source):
    # ponytail: lexical triage over pinned rows. Keep the culinary decisions in the overlay.
    display = item["source_measure"]
    raw = plain(item["original"]) if source == "wikibooks" else item["original"]
    signals = [name for name, pattern in SCREENS.items() if pattern.search(display + "\n" + raw)]
    if item["is_optional"]:
        signals.append("pantry_optional")
    if item.get("selected_source_text"):
        signals.append("v3_source_selection")
    measures = list(dict.fromkeys(MEASURE.findall(display) + MEASURE.findall(raw)))
    if len(measures) > 1:
        signals.append("multiple_amount_tokens")
    q, unit = item["quantity"], item["unit"]
    if q is not None and unit != "piece":
        amounts = set()
        for amount, name in METRIC.findall(display):
            name = name.lower()
            if name in {"kg", "千克", "公斤", "l", "升"} or name.startswith(("lit", "kilogram")):
                scale = 1000
            else:
                scale = 1
            kind = (
                "g"
                if name in {"kg", "g", "千克", "公斤", "克"} or name.endswith(("gram", "grams"))
                else "ml"
            )
            amounts.add((metric_amount(amount) * scale, kind))
        if (Decimal(q), unit) not in amounts:
            signals.append("structured_metric_not_literal_in_display")
    return signals, measures


def load_correction(baseline):
    """Return the derived candidate bundle, publisher evidence and new review ledger."""
    for path, expected in LEGACY_PINS.items():
        if v2.sha(path) != expected:
            raise ValueError(f"Pinned v3 input changed: {path}")
    bundle, evidence, history = v3.load_correction(baseline)
    assert {
        key: v3.hash_value(doc)
        for key, doc in zip(V3_DERIVED_PINS, (bundle, evidence, history), strict=True)
    } == V3_DERIVED_PINS
    overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
    assert overlay["version"] == VERSION
    edits = {row_key(row): row for row in overlay["ingredient_edits"]}
    notes = {row_key(row): row["reason"] for row in overlay["review_notes"]}
    assert len(edits) == len(overlay["ingredient_edits"])
    assert len(notes) == len(overlay["review_notes"])
    methods = overlay["method_edits"]
    assert all(edit["before"] != edit["after"] for edit in methods)
    edit_log, method_log, flagged, checked = [], [], [], []
    for wrapper, source in zip(bundle["recipes"], evidence["sources"], strict=True):
        data = wrapper["data"]
        key = v2.record_key(data)
        pin = {
            "source": key[0],
            "external_id": key[1],
            "revision_url": source["revision_url"],
            "original_sha256": source["original_sha256"],
        }
        old_hash = data["content_hash"]
        method_before = data["instructions"]
        applied_methods = [edit for edit in methods if v2.record_key(edit) == key]
        for edit in applied_methods:
            assert data["instructions"].count(edit["before"]) == 1, edit
            data["instructions"] = data["instructions"].replace(edit["before"], edit["after"], 1)
        changed_items = []
        for item in data["ingredients"]:
            identity = row_key({**pin, **item})
            checked.append([*identity, item["original"]])
            signals, measures = screen(item, key[0])
            note = notes.pop(identity, None)
            if edit := edits.pop(identity, None):
                before = {field: item.get(field) for field in edit["after"]}
                assert edit["after"].keys() <= FIELDS
                assert all(before[field] != value for field, value in edit["after"].items())
                for field, value in edit["after"].items():
                    if field == "quantity_policy" and value is None:
                        del item[field]
                    else:
                        item[field] = value
                changed_items.append(
                    {
                        **pin,
                        "canonical": item["canonical"],
                        "source_locator": item["source_locator"],
                        "original": item["original"],
                        "before": before,
                        "after": edit["after"],
                        "reason": edit["reason"],
                    }
                )
            if signals or note or edit:
                flagged.append(
                    {
                        **pin,
                        "canonical": item["canonical"],
                        "source_locator": item["source_locator"],
                        "original": item["original"],
                        "is_optional": item["is_optional"],
                        "structured_quantity": item["quantity"],
                        "structured_unit": item["unit"],
                        "served_measure": item["source_measure"],
                        "signals": signals,
                        "source_amount_tokens": measures,
                        "disposition": (
                            "edited"
                            if edit
                            else "reviewed_note"
                            if note
                            else "v3_selection_preserved"
                            if item.get("selected_source_text")
                            else "optional_preserved"
                            if item["is_optional"]
                            else "source_context_preserved"
                        ),
                        **({"review_note": note} if note else {}),
                    }
                )
        if changed_items or applied_methods:
            new_hash = digest({k: v for k, v in data.items() if k != "content_hash"})
            assert old_hash != new_hash
            for part in (data, wrapper["review"], wrapper["quality"], source):
                part["content_hash"] = new_hash
            revision = {"v3_content_hash": old_hash, "adjudicated_content_hash": new_hash}
            edit_log.extend({**edit, **revision} for edit in changed_items)
            if applied_methods:
                method_log.append(
                    {
                        **pin,
                        **revision,
                        "field": "instructions",
                        "before": method_before,
                        "after": data["instructions"],
                        "edits": applied_methods,
                    }
                )
    assert not edits and not notes
    assert len(checked) == 1547 and len(edit_log) == len(overlay["ingredient_edits"])
    assert sum(len(row["edits"]) for row in method_log) == len(methods)
    projected = deepcopy(bundle)
    for wrapper in projected["recipes"]:
        for item in wrapper["data"]["ingredients"]:
            if item.get("selected_source_text"):
                item["source_measure"] = item["selected_source_text"]
    second_replay.validate(baseline, projected, evidence)
    # V3's ledger and the original archive remain independently pinned.
    bundle["correction_version"] = evidence["correction_version"] = VERSION
    ledger = {
        "correction_version": VERSION,
        "v3_derived_sha256": V3_DERIVED_PINS,
        "overlay_file_sha256": v2.sha(OVERLAY),
        "held": history["held"],
        "ingredient_edits": edit_log,
        "method_edits": method_log,
        "source_review": {
            "rows_checked": len(checked),
            "by_source": dict(Counter(row[0] for row in checked)),
            "retained_source_rows_sha256": v3.hash_value(checked),
            "flagged_rows_by_disposition": dict(Counter(row["disposition"] for row in flagged)),
            "flagged_rows": flagged,
        },
    }
    return bundle, evidence, ledger


def verify_snapshot(legacy, frozen, bundle, ledger):
    """Allow only the audited import, method and ingredient changes from v3."""
    assert frozen.keys() == legacy.keys()
    assert all(
        frozen[key] == legacy[key] for key in legacy if key not in {"recipes", "environment"}
    )
    edits = {row_key(row): row for row in ledger["ingredient_edits"]}
    methods = {v2.record_key(row): row for row in ledger["method_edits"]}
    records = {v2.record_key(row["data"]): row for row in bundle["recipes"]}
    names = {
        row["ingredient"]["id"]: row["ingredient"]["normalized_name"]
        for row in frozen["ingredients"]
    }
    changed = set()
    for old, new in zip(legacy["recipes"], frozen["recipes"], strict=True):
        if old == new:
            continue
        imp = old["import"]
        key = v2.record_key(imp)
        assert key in records
        changed.add(key)
        wrapper = records[key]
        expected = deepcopy(old)
        import_row = expected["import"]
        import_row["content_hash"] = wrapper["data"]["content_hash"]
        old_data = import_row["data"]
        old_data["content_hash"] = import_row["content_hash"]
        old_data["quality_review"]["content_hash"] = import_row["content_hash"]
        old_data["curation"]["content_hash"] = import_row["content_hash"]
        if method := methods.get(key):
            assert expected["recipe"]["instructions"].startswith(method["before"])
            expected["recipe"]["instructions"] = expected["recipe"]["instructions"].replace(
                method["before"], method["after"], 1
            )
            old_data["instructions"] = method["after"]
        line_map = {names[line["ingredient_id"]]: line for line in expected["lines"]}
        for item in old_data["ingredients"]:
            if edit := edits.pop(row_key({**imp, **item}), None):
                line = line_map[item["canonical"]]
                for field, value in edit["after"].items():
                    if field == "quantity_policy" and value is None:
                        del item[field]
                        continue
                    item[field] = value
                    line[field] = value
        assert new == expected, key
    assert not edits
    assert changed == {v2.record_key(row) for row in ledger["ingredient_edits"]} | methods.keys()
    return len(changed)


def api_checks(engine, rows, omission_cases):
    """Exercise the normal recommendation endpoint over the entire SQLite catalog."""
    app = create_app(Settings(_env_file=None, database_url=None, rate_limit_enabled=False))

    def public_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = public_session
    requests = 0
    with TestClient(app) as client:

        def request(**values):
            nonlocal requests
            response = client.post(
                "/api/v1/recommendations",
                json={
                    "budget": None,
                    "recipe_scope": "all",
                    "limit": 100,
                    **values,
                },
            )
            requests += 1
            response.raise_for_status()
            result = response.json()
            assert result["applied_search_mode"] == "ordinary"
            return result

        def unpaged(**values):
            first = request(**values)
            results = first["recommendations"]
            for offset in range(100, first["total_feasible"], 100):
                results += request(offset=offset, **values)["recommendations"]
            indexed = {row["id"]: row for row in results}
            assert len(indexed) == len(results) == first["total_feasible"]
            return indexed

        missing = unpaged()
        covered = {}
        pantry, group = set(), set()
        for rid, required in rows.items():
            if len(pantry | required.keys()) > 200:
                stocked = unpaged(available_ingredients=sorted(pantry), cook_now=True)
                assert group <= stocked.keys()
                covered.update({rid: stocked[rid] for rid in group})
                pantry, group = set(), set()
            pantry.update(required)
            group.add(rid)
        stocked = unpaged(available_ingredients=sorted(pantry), cook_now=True)
        assert group <= stocked.keys()
        covered.update({rid: stocked[rid] for rid in group})
        for rid, expected in rows.items():
            for results, field in (
                (missing, "missing_ingredients"),
                (covered, "covered_ingredients"),
            ):
                actual = {
                    item["name"]: (
                        Decimal(item["quantity"]) if item["quantity"] is not None else None,
                        item["unit"],
                        item["source_measure"],
                    )
                    for item in results[rid][field]
                }
                assert actual == expected, (rid, field)
            assert not covered[rid]["missing_ingredients"]
            assert not missing[rid]["covered_ingredients"]
        for case in omission_cases:
            rid, required, optional = case["recipe_id"], case["required"], case["optional"]
            for name in case["omissions"]:
                result = unpaged(
                    available_ingredients=sorted((required | optional) - {name}),
                    cook_now=True,
                )
                assert (rid in result) == (name in optional), (rid, name)
                if name in optional:
                    assert rid not in unpaged(
                        available_ingredients=sorted(required),
                        excluded_ingredients=[name],
                        cook_now=True,
                    )
    return {
        "endpoint": "POST /api/v1/recommendations",
        "mode": "ordinary",
        "recipe_scope": "all",
        "full_catalog_requests": requests,
        "missing_and_covered_recipes": len(rows),
        "missing_and_covered_required_lines": sum(map(len, rows.values())),
        "http_omissions": [
            {
                "recipe_id": case["recipe_id"],
                "source": case["source"],
                "external_id": case["external_id"],
                "omitted": {
                    name: "allowed; explicit exclusion blocks"
                    if name in case["optional"]
                    else "blocked"
                    for name in case["omissions"]
                },
            }
            for case in omission_cases
        ],
    }


def serving_checks(frozen, bundle, ledger):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    baseline_keys = {v2.record_key(row["import"]) for row in frozen["recipes"][:927]}
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            recipes = seed_public(session, frozen)
            assert len(recipes) == 1085
            rows = {
                v2.record_key(
                    {"source": r.import_record.source, "external_id": r.import_record.external_id}
                ): r
                for r in list_recipe_candidates(session)
                if r.import_record
            }
            held = {v2.record_key(row) for row in ledger["held"]}
            assert not held & rows.keys()
            expected = {}
            omission_cases = []
            omissions = Counter()
            http_omissions = {
                ("howtocook", "howtocook-b9ce9dd134001c23"): ["carrot"],
                ("howtocook", "howtocook-eaaaaa89ddc317c1"): [
                    "chinese fermented broad bean chili paste",
                ],
                ("wikibooks", "43383"): ["yogurt"],
                ("wikibooks", "119575"): ["bread crumbs", "parmesan cheese", "ground veal"],
                ("wikibooks", "447118"): ["salt", "black pepper"],
                ("howtocook", "howtocook-c8756846df80e0f4"): ["onion"],
            }
            for wrapper in bundle["recipes"]:
                data = wrapper["data"]
                key = v2.record_key(data)
                assert key not in baseline_keys
                recipe = rows[key]
                items = data["ingredients"]
                required = {i["canonical"] for i in items if not i["is_optional"]}
                optional = {i["canonical"] for i in items if i["is_optional"]}
                if names := http_omissions.pop(key, None):
                    omission_cases.append(
                        {
                            "recipe_id": recipe.id,
                            "source": key[0],
                            "external_id": key[1],
                            "required": required,
                            "optional": optional,
                            "omissions": names,
                        }
                    )
                expected[recipe.id] = {
                    i["canonical"]: (
                        Decimal(i["quantity"]) if i["quantity"] is not None else None,
                        i["unit"],
                        i["source_measure"],
                    )
                    for i in items
                    if not i["is_optional"]
                }

                def evaluate(pantry, current=recipe, **values):
                    return evaluate_recipe(
                        current,
                        MealSearchConstraints.model_validate(
                            {
                                "budget": None,
                                "cook_now": True,
                                "available_ingredients": sorted(pantry),
                                **values,
                            }
                        ),
                    )

                stocked = required | optional
                full = evaluate(stocked)
                assert full is not None
                assert full.instructions.split("\n\nSource:", 1)[0].startswith(data["instructions"])
                for name in required:
                    assert evaluate(stocked - {name}) is None, (key, name)
                    omissions["required_omission_blocked"] += 1
                for name in optional:
                    result = evaluate(stocked - {name})
                    assert result is not None, (key, name)
                    assert all(line.name != name for line in result.covered_ingredients)
                    assert evaluate(required, excluded_ingredients=[name]) is None
                    omissions["optional_omission_allowed_and_explicit_exclusion_blocked"] += 1
                if "cooking oil" in required | optional:
                    for request in (
                        {"restrictions": ["peanut"]},
                        {"restrictions": ["soy"]},
                        {"excluded_ingredients": ["peanut oil"]},
                        {"excluded_ingredients": ["soybean oil"]},
                    ):
                        assert evaluate(stocked, **request) is None
                    omissions["generic_oil_safety_holds"] += 4
                if key == ("wikibooks", "119575"):
                    assert evaluate(stocked, restrictions=["beef"]) is None
                    assert evaluate(stocked, excluded_ingredients=["BeEf"]) is None
                    omissions["veal_beef_restriction_and_exclusion"] = 2
            scenarios = meal_counts(session, datetime.fromisoformat(frozen["captured_at"]))
            assert not http_omissions
        api = api_checks(engine, expected, omission_cases)
    finally:
        engine.dispose()
    return scenarios, {**api, **omissions, "held_absent": len(held)}


def publisher_inventory(evidence, ledger, frozen):
    _, raw_path = v2.original_inputs()
    original = second_replay.load_bundle(raw_path)["sources"]
    admitted = {v2.record_key(row): row for row in evidence["sources"]}
    held = {v2.record_key(row): row for row in ledger["held"]}
    added = {v2.record_key(row["import"]): row["recipe"]["id"] for row in frozen["recipes"][927:]}
    assert len(original) == 166 and len(admitted) == len(added) == 158 and len(held) == 8
    assert admitted.keys() == added.keys()
    assert not (admitted.keys() & held.keys())
    assert {v2.record_key(row) for row in original} == admitted.keys() | held.keys()
    items = []
    for row in original:
        key = v2.record_key(row)
        assert hashlib.sha256(row["source_text"].encode()).hexdigest() == row["original_sha256"]
        if source := admitted.get(key):
            assert source == {**row, "content_hash": source["content_hash"]}
            status = {
                "recipe_id": added[key],
                "adjudicated_content_hash": source["content_hash"],
            }
        else:
            assert held[key]["original_sha256"] == row["original_sha256"]
            assert held[key]["revision_url"] == row["revision_url"]
            status = {"held_reason": held[key]["reason"]}
        items.append(
            {
                **{
                    field: row[field]
                    for field in ("source", "external_id", "revision_url", "original_sha256")
                },
                **status,
            }
        )
    return items


def changed_index_documents(legacy, frozen):
    before, after = candidates(legacy), candidates(frozen)
    changed = {}
    for kind, function, fingerprint in (
        ("ordinary", semantic.recipe_text, semantic.fingerprint),
        ("source_aware", source_evidence.source_text, source_evidence.fingerprint),
    ):
        changed[kind] = [
            {"recipe_id": old.id, "before": fingerprint(first), "after": fingerprint(second)}
            for old, new in zip(before, after, strict=True)
            if (first := function(old)) != (second := function(new))
        ]
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run with assertions enabled")
    if args.snapshot.resolve() == args.report.resolve() or any(
        p.exists() for p in (args.snapshot, args.report)
    ):
        parser.error("Use separate new snapshot and report paths")
    baseline, baseline_hash = load(v3.BASELINE)
    bundle, evidence, ledger = load_correction(baseline)
    legacy, legacy_payload_sha256 = load(LEGACY)
    snapshot, report = second_replay.replay(baseline, bundle)
    snapshot["environment"] = VERSION
    payload = json.dumps(snapshot, default=encoded, sort_keys=True, ensure_ascii=False).encode()
    frozen = json.loads(payload)
    changed = verify_snapshot(legacy, frozen, bundle, ledger)
    for name in ("recipes", "ingredients"):
        assert frozen[name][: len(baseline[name])] == baseline[name]
    assert report["prices_added"] == 0
    assert (report["baseline_recipes"], report["additions"], report["replay_recipes"]) == (
        927,
        158,
        1085,
    )
    report["fidelity"] = verify_sources(baseline, frozen)
    report["scenarios"], report["serving_checks"] = serving_checks(frozen, bundle, ledger)
    compressed = gzip.compress(payload, mtime=0)
    report.update(
        correction_version=VERSION,
        baseline_payload_sha256=baseline_hash,
        v3_payload_sha256=legacy_payload_sha256,
        price_clock=frozen["captured_at"],
        payload_sha256=hashlib.sha256(payload).hexdigest(),
        snapshot_file_sha256=hashlib.sha256(compressed).hexdigest(),
        exact_baseline_recipe_and_ingredient_prefixes=True,
        exact_v3_ingredients_and_price_rows=True,
        edited_recipes=changed,
        exact_delta=ledger,
        original_publisher_inventory=publisher_inventory(evidence, ledger, frozen),
        changed_index_documents=changed_index_documents(legacy, frozen),
        operator_input={
            "derivation": (
                "research.everyday_sources.second_replay_adjudicated.load_correction(baseline)"
            ),
            "canonical_hash_encoding": "UTF-8 JSON, sorted keys, ensure_ascii=false, compact",
            "bundle_sha256": v3.hash_value(bundle),
            "evidence_sha256": v3.hash_value(evidence),
            "ledger_sha256": v3.hash_value(ledger),
            "pinned_input_file_sha256": {
                path.relative_to(v3.ROOT).as_posix(): sha
                for path, sha in {
                    **v3.PINS,
                    **LEGACY_PINS,
                    OVERLAY: v2.sha(OVERLAY),
                    Path(__file__): v2.sha(Path(__file__)),
                }.items()
            },
            "baseline_recipes": 927,
            "admitted": 158,
            "held": 8,
            "total": 1085,
            "publisher_rows": 166,
        },
    )
    report_bytes = (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode()
    with args.snapshot.open("xb") as output:
        output.write(compressed)
    with args.report.open("xb") as output:
        output.write(report_bytes)
    print(
        json.dumps(
            {
                "snapshot_file_sha256": report["snapshot_file_sha256"],
                "report_file_sha256": hashlib.sha256(report_bytes).hexdigest(),
                "edited_recipes": changed,
                "edited_ingredient_rows": len(ledger["ingredient_edits"]),
                "serving_checks": report["serving_checks"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
