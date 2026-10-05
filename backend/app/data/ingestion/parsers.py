"""Deterministic source-specific parsers and bounded, auditable outcomes."""

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction

from app.core.pricing import STALE_DAYS
from app.data.ingestion.mappings import CANONICAL, MOA_PRODUCTS, RICE_PRODUCTS, TAICHUNG_PRODUCTS
from app.data.ingestion.normalize import (
    decimal_amount,
    ingredient_alias,
    normalize_measure,
    observation_date,
)

PRICE_URLS = {
    "taichung": "https://newdatacenter.taichung.gov.tw/api/v1/no-auth/resource.download"
    "?rid=495aff49-3547-4055-aacd-f0781c6f733e",
    "moa-trade": "https://data.moa.gov.tw/Service/OpenData/FromM/FarmTransData.aspx"
    "?IsTransData=1&UnitId=037&%24top=1000&%24skip=0",
    "moa-rice": "https://data.moa.gov.tw/Service/OpenData/FromM/RicepriceData.aspx"
    "?IsTransData=1&UnitId=266&%24top=1000&%24skip=0",
}
AGENCIES = {
    "taichung": "Taichung City Economic Development Bureau",
    "moa-trade": "Ministry of Agriculture / Agriculture and Food Agency",
    "moa-rice": "Ministry of Agriculture / Agriculture and Food Agency",
}
DATASETS = {"taichung": "84539", "moa-trade": "8066", "moa-rice": "17092"}


def digest(data: dict) -> str:
    encoded = json.dumps(
        data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
    )
    return hashlib.sha256(encoded.encode()).hexdigest()


@dataclass
class Batch:
    recipes: list[dict] = field(default_factory=list)
    prices: list[dict] = field(default_factory=list)
    reports: dict = field(default_factory=dict)
    failures: dict = field(default_factory=dict)

    def audit(self, fetched_at: datetime) -> dict:
        pairs = {
            (item["canonical"], item["unit"])
            for recipe in self.recipes
            for item in recipe["ingredients"]
            if item.get("canonical") and item.get("unit")
        }
        price_pairs = {(price["canonical"], price["unit"]) for price in self.prices}
        covered = sorted({name for name, unit in pairs & price_pairs})
        complete = [recipe for recipe in self.recipes if not recipe["issues"]]
        complete_pairs = {
            (item["canonical"], item["unit"])
            for recipe in complete
            for item in recipe["ingredients"]
        }

        def candidate(recipe):
            ingredients = recipe["ingredients"]
            normalized = sum(bool(i.get("canonical") and i.get("quantity")) for i in ingredients)
            pairs = {(i.get("canonical"), i.get("unit")) for i in ingredients}
            return {
                "source": recipe.get("source", "themealdb"),
                "external_id": recipe["external_id"],
                "name": recipe["name"],
                "source_url": recipe["source_url"],
                "content_hash": recipe["content_hash"],
                "ingredient_count": len(ingredients),
                "normalized_ingredients": normalized,
                "normalized_fraction": f"{normalized}/{len(ingredients)}",
                "unresolved_ingredients": len(ingredients) - normalized,
                "unmapped_ingredients": sum(not i.get("canonical") for i in ingredients),
                "unsupported_measures": sum(not i.get("quantity") for i in ingredients),
                "all_quantities_usable": bool(ingredients)
                and all(i.get("quantity") for i in ingredients),
                "catalog_precision_usable": bool(ingredients)
                and all(
                    i.get("quantity")
                    and Decimal(i["quantity"]) == Decimal(i["quantity"]).quantize(Decimal(".001"))
                    for i in ingredients
                ),
                "compatible_priced_ingredients": len(pairs & price_pairs),
                "license": recipe.get("license", {}),
                "review_status": "pending",
                "issues": recipe["issues"],
                "ingredients": ingredients,
            }

        ranked = sorted(
            self.recipes,
            key=lambda r: (
                -Fraction(
                    sum(bool(i.get("canonical") and i.get("quantity")) for i in r["ingredients"]),
                    max(1, len(r["ingredients"])),
                ),
                len(r["issues"]),
                len(r["ingredients"]),
                r.get("source", "themealdb"),
                r["external_id"],
            ),
        )
        price_sources_available = all(
            source in self.reports
            and source not in self.failures
            and not self.reports[source].get("truncated")
            for source in PRICE_URLS
        )
        fully_priced = sum(
            all((i["canonical"], i["unit"]) in price_pairs for i in r["ingredients"])
            for r in complete
        )
        return {
            "fetched_at": fetched_at.isoformat(),
            "dry_run": True,
            "sources": self.reports,
            "failures": self.failures,
            "combined_recipes": {
                "unique_candidates": len(self.recipes),
                "fully_normalizable": len(complete),
                "quarantined": len(self.recipes) - len(complete),
                "canonical_vocabulary_size": len(CANONICAL),
                "near_candidates": sum(
                    0
                    < sum(not (i.get("canonical") and i.get("quantity")) for i in r["ingredients"])
                    <= 2
                    for r in self.recipes
                ),
                "near_definition": "One or two unresolved rows; still needs full human review.",
            },
            "curation_queue": [candidate(r) for r in ranked[:20]],
            "intersection": {
                "normalized_recipe_ingredients": len({name for name, _ in pairs}),
                "compatible_official_price_ingredients": len(covered),
                "ingredients": covered,
                "price_coverage_complete": price_sources_available,
                "fully_priced_recipes_in_obtained_sample": fully_priced,
                "fully_priced_recipes": fully_priced if price_sources_available else None,
                "fully_normalizable_recipe_price_ingredients": sorted(
                    {name for name, _ in complete_pairs & price_pairs}
                ),
                "note": "Partial normalized rows included; no recipe is production-promoted. "
                "Matching canonical identity AND unit required; stale references remain flagged.",
            },
        }


def parse_meals(payloads: list[tuple[str, object]], fetched_at: datetime) -> tuple[list, dict]:
    recipes = {}
    malformed = duplicates = fetched = 0
    for url, payload in payloads:
        if not isinstance(payload, dict) or "meals" not in payload:
            raise ValueError("TheMealDB payload must contain meals")
        rows = payload["meals"]
        if rows is None:
            continue
        if not isinstance(rows, list) or len(rows) > 1000:
            raise ValueError("TheMealDB response exceeds the 1000-meal page bound")
        for row in rows:
            fetched += 1
            if not isinstance(row, dict) or not str(row.get("idMeal", "")).isdigit():
                malformed += 1
                continue
            issues, ingredients = [], []
            for index in range(1, 21):
                original = row.get(f"strIngredient{index}")
                measure = row.get(f"strMeasure{index}")
                if (original is None or isinstance(original, str) and not original.strip()) and (
                    measure is None or isinstance(measure, str) and not measure.strip()
                ):
                    continue
                if not isinstance(original, str) or not original.strip():
                    issues.append(f"malformed ingredient slot {index}")
                    continue
                canonical = ingredient_alias(original)
                item = {
                    "original": original,
                    "measure": measure
                    if isinstance(measure, str) or measure is None
                    else str(measure),
                    "canonical": canonical,
                }
                if canonical is None:
                    issues.append(f"unmapped ingredient: {original}")
                try:
                    if not isinstance(measure, str):
                        raise ValueError("Missing measure")
                    amount, unit = normalize_measure(measure, canonical)
                    item.update(quantity=str(amount), unit=unit)
                except ValueError:
                    issues.append(f"unsupported measure: {measure}")
                ingredients.append(item)
            for key in ("strMeal", "strInstructions"):
                if not isinstance(row.get(key), str) or not row[key].strip():
                    issues.append(f"missing {key}")
            if not ingredients:
                issues.append("no ingredients")
            data = {
                "source": "themealdb",
                "external_id": str(row["idMeal"]),
                "name": row.get("strMeal"),
                "instructions": row.get("strInstructions"),
                "original_source": row.get("strSource"),
                "category": row.get("strCategory"),
                "source_tags": row.get("strTags"),
                "area": row.get("strArea"),
                "ingredients": ingredients,
                "issues": issues,
                "license": {
                    "status": "pending-rights-review",
                    "role": "development/candidate",
                    "terms_url": "https://www.themealdb.com/terms_of_use.php",
                    "attribution": "TheMealDB and original recipe author/source",
                    "production_note": "Development key does not grant production redistribution.",
                },
                "normalization_policy": "exact-aliases-units-v2",
            }
            for key in (
                "name",
                "instructions",
                "original_source",
                "category",
                "source_tags",
                "area",
            ):
                if data[key] is not None and not isinstance(data[key], str):
                    data[key] = str(data[key])
                    issues.append(f"malformed {key}")
            data["content_hash"] = digest(data)
            data["source_url"] = url
            data["fetched_at"] = fetched_at.isoformat()
            existing = recipes.get(data["external_id"])
            if existing:
                duplicates += 1
                if existing["content_hash"] != data["content_hash"]:
                    raise ValueError("Conflicting duplicate TheMealDB ID; refuse ambiguous batch")
            else:
                recipes[data["external_id"]] = data
    result = sorted(recipes.values(), key=lambda row: row["external_id"])
    return result, recipe_report(result, fetched, malformed, duplicates)


def recipe_report(
    result: list[dict], fetched: int, malformed: int = 0, duplicates: int = 0
) -> dict:
    """Same metrics across adapters; count unique candidate rows, not refetches."""
    source_names = {i["original"].strip().lower() for r in result for i in r["ingredients"]}
    unmapped = Counter(
        i["original"] for r in result for i in r["ingredients"] if not i.get("canonical")
    )
    unsupported = Counter(
        str(i["measure"]) for r in result for i in r["ingredients"] if not i.get("quantity")
    )
    accepted = sum(not row["issues"] for row in result)
    return {
        "records_fetched": fetched,
        "unique_recipes": len(result),
        "normalizable": accepted,
        "quarantined": len(result) - accepted + malformed,
        "malformed": malformed,
        "duplicates": duplicates,
        "unique_source_ingredients": len(source_names),
        "canonical_ingredients_mapped": len(
            {i["canonical"] for r in result for i in r["ingredients"] if i.get("canonical")}
        ),
        "canonical_with_normalized_requirements": len(
            {
                i["canonical"]
                for r in result
                for i in r["ingredients"]
                if i.get("canonical") and i.get("quantity")
            }
        ),
        "unsupported_measure_occurrences": sum(unsupported.values()),
        "unsupported_measures": dict(sorted(unsupported.items())),
        "unmapped_ingredient_occurrences": sum(unmapped.values()),
        "unmapped_ingredients": dict(sorted(unmapped.items())),
        "promotion": "Requires reviewed quantities, servings/prep, restrictions and rights; "
        "source categories/tags never become safety labels.",
    }


def parse_prices(source: str, payload: object, fetched_at: datetime) -> tuple[list, dict]:
    if not isinstance(payload, list) or len(payload) > 20000:
        raise ValueError("Expected a bounded government JSON row array")
    prices, dates = {}, []
    unmapped, rejected = Counter(), Counter()
    mapped_rows = stale_rows = stale = duplicates = 0
    for row in payload:
        try:
            if not isinstance(row, dict):
                raise ValueError("non-object row")
            date_key = {"taichung": "訪價日期", "moa-trade": "交易日期", "moa-rice": "pt_date_day"}[
                source
            ]
            observed = observation_date(row.get(date_key))
            if observed.date() > (fetched_at + timedelta(hours=8)).date():
                raise ValueError("future observation")
            dates.append(observed.date().isoformat())
            is_stale = (
                (fetched_at + timedelta(hours=8)).date() - observed.date()
            ).days > STALE_DAYS
            stale_rows += is_stale
            location = row.get("CityName" if source == "moa-rice" else "市場名稱")
            if isinstance(location, str) and re.match(r"^\s*[（(]停[）)]", location):
                raise ValueError("explicitly stopped market")
            if source == "moa-trade":
                if row.get("作物代號") == "rest" or row.get("作物名稱") == "休市":
                    raise ValueError("market closed")
                if "交易量" in row:
                    decimal_amount(row["交易量"])
        except ValueError as error:
            rejected[str(error)] += 1
            continue
        if source == "taichung":
            location = row.get("市場名稱")
            candidates = [
                (key, TAICHUNG_PRODUCTS.get(key), value, "retail", "1", "台斤", "600")
                for key, value in row.items()
                if key not in {"市場名稱", "訪價日期"}
            ]
        elif source == "moa-trade":
            location = row.get("市場名稱")
            product = str(row.get("作物名稱", ""))
            candidates = [
                (
                    product,
                    MOA_PRODUCTS.get(product),
                    row.get("平均價"),
                    "wholesale",
                    "1",
                    "kg",
                    "1000",
                )
            ]
        else:
            location = row.get("CityName")
            candidates = []
            for key, value in row.items():
                if not key.startswith("pt_") or not key.endswith("_price"):
                    continue
                mapping = RICE_PRODUCTS.get(key)
                if mapping:
                    canonical, product, kind, quantity, unit = mapping
                    candidates.append(
                        (product, canonical, value, kind, quantity, unit, str(int(quantity) * 1000))
                    )
                else:
                    unmapped[key] += 1
        row_mapped = False
        for product, canonical, value, kind, quantity, unit, grams in candidates:
            if not canonical:
                unmapped[product] += 1
                continue
            try:
                amount = decimal_amount(value)
                if amount >= Decimal("10000000000") or amount != amount.quantize(Decimal(".01")):
                    raise ValueError("price exceeds storage precision")
                if not isinstance(location, str) or not location.strip():
                    raise ValueError("missing market/location")
                if source == "moa-trade" and "上價" in row and "下價" in row:
                    high, low = Decimal(str(row["上價"])), Decimal(str(row["下價"]))
                    if not high.is_finite() or not low.is_finite() or min(high, low) < 0:
                        raise ValueError("invalid published price bounds")
                    if high > 0 and low > 0 and not low <= amount <= high:
                        raise ValueError("mean outside published price bounds")
            except (ValueError, ArithmeticError) as error:
                rejected[f"{product}: {error}"] += 1
                continue
            data = {
                "canonical": canonical,
                "original_product": product,
                "source_product_code": str(row.get("作物代號", "")),
                "source_market_code": str(row.get("市場代號", "")),
                "price": format(amount, ".2f"),
                "currency": "TWD",
                "source_quantity": quantity,
                "source_unit": unit,
                "quantity": grams,
                "unit": "g",
                "observed_at": observed.isoformat(),
                "agency": AGENCIES[source],
                "dataset": DATASETS[source],
                "location": location,
                "kind": kind,
            }
            fingerprint = digest(data)
            if fingerprint in prices:
                duplicates += 1
                continue
            data.update(
                fingerprint=fingerprint,
                source=source,
                source_url=PRICE_URLS[source],
                fetched_at=fetched_at.isoformat(),
                raw_row_hash=digest(row),
            )
            prices[fingerprint] = data
            stale += is_stale
            row_mapped = True
        mapped_rows += row_mapped
    values = list(prices.values())
    return sorted(values, key=lambda row: row["fingerprint"]), {
        "records_fetched": len(payload),
        "license": {
            "name": "Taiwan Government Open Data License v1",
            "dataset_url": f"https://data.gov.tw/dataset/{DATASETS[source]}",
            "attribution": AGENCIES[source],
        },
        "mapped_records": mapped_rows,
        "mapped_observations": len(values),
        "unique_canonical_ingredients": len({row["canonical"] for row in values}),
        "coverage": dict(sorted(Counter(row["canonical"] for row in values).items())),
        "retail_observations": sum(row["kind"] == "retail" for row in values),
        "wholesale_observations": sum(row["kind"] == "wholesale" for row in values),
        "oldest_observation": min(dates, default=None),
        "newest_observation": max(dates, default=None),
        "observation_date_count": len(set(dates)),
        "oldest_valid_observation": min((r["observed_at"][:10] for r in values), default=None),
        "newest_valid_observation": max((r["observed_at"][:10] for r in values), default=None),
        "stale_rows": stale_rows,
        "stale_mapped_observations": stale,
        "stale_after_days": STALE_DAYS,
        "unmapped_observations": sum(unmapped.values()),
        "unmapped_products": dict(sorted(unmapped.items())),
        "rejected_observations_or_rows": sum(rejected.values()),
        "rejections": dict(sorted(rejected.items())),
        "duplicate_observations": duplicates,
        "bounded_sample": source.startswith("moa-"),
    }
