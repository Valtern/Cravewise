"""Prices-only, run-and-exit job. No startup hooks, recipe fetching or migrations."""

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.core.modeled_prices import MODEL_SOURCE, usable_model
from app.core.pricing import STALE_DAYS
from app.data.ingestion.cli import fetch_json, fetch_price_source
from app.data.ingestion.mappings import CANONICAL
from app.data.ingestion.parsers import AGENCIES, DATASETS, PRICE_URLS, digest, parse_prices
from app.data.ingestion.storage import observation_fields
from app.data.price_conversions import converted_references
from app.data.seed_catalog import check_development_target
from app.models import (
    DailyPriceReference,
    Ingredient,
    IngredientPrice,
    PriceObservation,
    PriceSourceRow,
)
from app.repositories.recipes import list_recipe_candidates
from app.services.recommendations import price_basis, price_evidence, reference_price

POLICY = "official-daily-consensus-v2"
# Scale-independent safeguards, deliberately wider than ordinary market variation.
# Railway research found gradual MOA spreads up to 9.64x, but Taichung extremes
# separated from ordinary quotes by about 20x. See backend/README.md for evidence.
GAP_RATIO = Decimal(5)
SPREAD_RATIO = Decimal(10)
CONSENSUS_RATIO = Decimal(3)


def comparable_quotes(rows: list[dict]) -> tuple[list[dict], str | None]:
    """A separated, coherent 2/3 majority needs at least three distinct markets."""
    rows = sorted(rows, key=lambda r: (Decimal(r["price"]), r["fingerprint"]))
    clusters = [[rows[0]]]
    for row in rows[1:]:
        if Decimal(row["price"]) > Decimal(clusters[-1][-1]["price"]) * GAP_RATIO:
            clusters.append([])
        clusters[-1].append(row)
    if (
        len(clusters) == 1
        and Decimal(rows[-1]["price"]) <= Decimal(rows[0]["price"]) * SPREAD_RATIO
    ):
        return rows, None

    def markets(values):
        return {(r["location"], r["source_market_code"]) for r in values}

    consensus = [
        cluster
        for cluster in clusters
        if len(markets(cluster)) >= 3
        and len(cluster) * 3 >= len(rows) * 2
        and len(markets(cluster)) * 3 >= len(markets(rows)) * 2
        and Decimal(cluster[-1]["price"]) <= Decimal(cluster[0]["price"]) * CONSENSUS_RATIO
    ]
    if len(consensus) == 1:
        return consensus[0], "extreme separated from supported market consensus"
    return [], "contradictory group without supported market consensus"


def reference_amount(total: Decimal, count: int, quantity: Decimal) -> Decimal:
    """Exact Decimal ceiling at the reference boundary, including recurring means."""
    cents, remainder = divmod(total * Decimal(10000), count * quantity)
    return (cents + bool(remainder)) / Decimal(100)


def source_url(source: str, now: datetime) -> str:
    """Four Taiwan calendar days, including today, cover delayed/corrected MOA data."""
    url = PRICE_URLS[source]
    if source.startswith("moa-"):
        today = (now.astimezone(UTC) + timedelta(hours=8)).date()

        def roc(day):
            return f"{day.year - 1911:03}.{day.month:02}.{day.day:02}"

        parts = urlsplit(url)
        params = dict(parse_qsl(parts.query)) | {
            "StartDate": roc(today - timedelta(days=3)),
            "EndDate": roc(today),
        }
        url = urlunsplit(parts._replace(query=urlencode(params)))
    return url


def derive_references(observations: list[dict], now: datetime) -> tuple[list[dict], dict]:
    """Preserve inputs; derive only comparable quotes with defensible consensus."""
    logical = defaultdict(list)
    for row in {r["fingerprint"]: r for r in observations}.values():
        key = tuple(
            row[k]
            for k in (
                "source",
                "dataset",
                "location",
                "source_market_code",
                "original_product",
                "source_product_code",
                "kind",
                "observed_at",
                "unit",
            )
        )
        logical[key].append(row)
    groups = defaultdict(list)
    conflicts = defaultdict(list)
    rejected = Counter()
    today = (now.astimezone(UTC) + timedelta(hours=8)).date()
    for rows in logical.values():
        row = rows[0]
        day = datetime.fromisoformat(row["observed_at"]).date()
        if not 0 <= (today - day).days <= STALE_DAYS:
            rejected["stale or future observation"] += len(rows)
            continue
        key = (row["source"], row["canonical"], row["kind"], day.isoformat(), row["unit"])
        if len(rows) != 1:
            rejected["conflicting same-market/product/date quotes"] += len(rows)
            conflicts[key].extend(rows)
            continue
        groups[key].append(row)
    references = []
    examples = []
    candidates = contributors = outliers = refused = refused_observations = 0
    for (source, canonical, kind, day, unit), rows in sorted(groups.items()):
        quantities = {Decimal(r["quantity"]) for r in rows}
        if len(quantities) != 1 or unit != "g":
            rejected["incompatible native reference quantities/units"] += len(rows)
            continue
        native_quantity = quantities.pop()
        candidates += len(rows)
        considered = rows
        conflict_rows = conflicts[(source, canonical, kind, day, unit)]
        before_total = sum((Decimal(r["price"]) for r in considered), Decimal(0))
        rows, reason = comparable_quotes(considered)
        if reason:
            excluded = sorted(
                set(r["fingerprint"] for r in considered) - {r["fingerprint"] for r in rows}
            )
            rejected[reason] += len(excluded)
            outliers += len(excluded) if rows else 0
            refused += not rows
            refused_observations += len(considered) if not rows else 0
            examples.append(
                {
                    "canonical": canonical,
                    "kind": kind,
                    "day": day,
                    "candidate_count": len(considered),
                    "contributor_count": len(rows),
                    "excluded_count": len(excluded),
                    "reason": reason,
                    "native_quantity": str(native_quantity),
                    "native_min": str(min(Decimal(r["price"]) for r in considered)),
                    "native_max": str(max(Decimal(r["price"]) for r in considered)),
                    "before_reference": format(
                        reference_amount(before_total, len(considered), native_quantity), ".2f"
                    ),
                    "after_reference": None,
                }
            )
        if not rows:
            continue
        contributors += len(rows)
        total = sum((Decimal(r["price"]) for r in rows), Decimal(0))
        # Mean TWD per 100g, rounded upward once to cents. Decimal divmod avoids
        # rounding a recurring division before deciding the exact ceiling.
        price = reference_amount(total, len(rows), native_quantity)
        if reason:
            examples[-1]["after_reference"] = format(price, ".2f")
        data = {
            "policy": POLICY,
            "source": source,
            "dataset": DATASETS[source],
            "canonical": canonical,
            "kind": kind,
            "day": day,
            "unit": unit,
            "reference_quantity": "100",
            "rounded_price": format(price, ".2f"),
            "sample_count": len(rows),
            "native_price_sum": str(total),
            "native_quantity": str(native_quantity),
            "native_min": str(min(Decimal(r["price"]) for r in rows)),
            "native_max": str(max(Decimal(r["price"]) for r in rows)),
            "observation_fingerprints": sorted(r["fingerprint"] for r in rows),
            "candidate_observation_fingerprints": sorted(r["fingerprint"] for r in considered),
            "excluded_observations": [
                {"fingerprint": fingerprint, "reason": reason}
                for fingerprint in (excluded if reason else [])
            ]
            + [
                {
                    "fingerprint": r["fingerprint"],
                    "reason": "conflicting same-market/product/date quotes",
                }
                for r in sorted(conflict_rows, key=lambda r: r["fingerprint"])
            ],
        }
        data["candidate_observation_fingerprints"] = sorted(
            r["fingerprint"] for r in considered + conflict_rows
        )
        fingerprint = digest(data)
        # Raw rows can change unrelated product columns without changing this price.
        data["raw_row_hashes"] = sorted({r["raw_row_hash"] for r in considered + conflict_rows})
        references.append({"fingerprint": fingerprint, "data": data})
    return references, {
        "derivation_exclusions": dict(sorted(rejected.items())),
        "candidate_observations": candidates,
        "contributors_used": contributors,
        "contradictions_excluded": outliers,
        "groups_refused": refused,
        "observations_in_refused_groups": refused_observations,
        "groups_before_contradiction_filter": len(groups),
        "contradiction_groups": len(examples),
        "contradiction_examples": sorted(
            examples, key=lambda e: (e["day"], e["canonical"], e["kind"]), reverse=True
        )[:12],
    }


def save_source(
    session: Session,
    source: str,
    url: str,
    fetched: dict,
    observations: list[dict],
    references: list[dict],
    now: datetime,
) -> dict:
    """Caller commits each source independently. Immutable inputs, versioned outputs."""
    if session.bind.dialect.name == "postgresql":
        lock = int.from_bytes(
            hashlib.sha256(f"price-sync:{source}".encode()).digest()[:8], signed=True
        )
        session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock})
    raw = {}
    for value in fetched["rows"]:
        data = value if isinstance(value, dict) else {"malformed_row": value}
        raw[digest(value)] = json.loads(json.dumps(data, ensure_ascii=False, default=str))
    existing_raw = set(
        session.scalars(
            select(PriceSourceRow.content_hash).where(
                PriceSourceRow.source == source, PriceSourceRow.content_hash.in_(raw)
            )
        )
    )
    session.add_all(
        [
            PriceSourceRow(
                source=source,
                dataset=DATASETS[source],
                agency=AGENCIES[source],
                source_url=url,
                content_hash=hash_,
                fetched_at=now,
                data=data,
            )
            for hash_, data in raw.items()
            if hash_ not in existing_raw
        ]
    )
    # Bulk check before staging to avoid one round trip per historical observation.
    existing_obs = set()
    # One Taichung row has many product quotes. Bound query parameters even if
    # the returned history grows; this is still far fewer round trips than row staging.
    for offset in range(0, len(observations), 1000):
        existing_obs.update(
            session.scalars(
                select(PriceObservation.fingerprint).where(
                    PriceObservation.source == source,
                    PriceObservation.fingerprint.in_(
                        [r["fingerprint"] for r in observations[offset : offset + 1000]]
                    ),
                )
            )
        )
    new_obs = [row for row in observations if row["fingerprint"] not in existing_obs]
    session.add_all([PriceObservation(**observation_fields(row)) for row in new_obs])
    ingredients = {i.normalized_name: i for i in session.scalars(select(Ingredient))}
    old_refs = list(
        session.scalars(
            select(DailyPriceReference)
            .where(
                DailyPriceReference.source == source,
                or_(
                    DailyPriceReference.is_current.is_(True),
                    DailyPriceReference.fingerprint.in_([r["fingerprint"] for r in references]),
                ),
            )
            .options(
                joinedload(DailyPriceReference.price_record).joinedload(IngredientPrice.ingredient)
            )
        )
    )
    by_hash = {r.fingerprint: r for r in old_refs}
    current = {(r.data["canonical"], r.kind, r.data["unit"]): r for r in old_refs if r.is_current}
    added = activated = unavailable = 0
    for reference in references:
        data, hash_ = reference["data"], reference["fingerprint"]
        ingredient = ingredients.get(data["canonical"])
        if not ingredient:
            unavailable += 1
            continue  # No silent active ingredient/catalog expansion.
        row = by_hash.get(hash_)
        if row is None:
            price = IngredientPrice(
                ingredient=ingredient,
                quantity=Decimal(data["reference_quantity"]),
                unit=data["unit"],
                estimated_price=Decimal(data["rounded_price"]),
                currency="TWD",
                source=(
                    f"Official Taiwan estimated standard-unit {DATASETS[source]} / {data['kind']}"
                    if data.get("conversion")
                    else f"Official Taiwan daily {DATASETS[source]} / {data['kind']}"
                ),
                observed_at=datetime.fromisoformat(data["day"]).replace(tzinfo=UTC),
            )
            row = DailyPriceReference(
                fingerprint=hash_,
                source=source,
                dataset=DATASETS[source],
                kind=data["kind"],
                data=data,
                price_record=price,
                is_current=False,
            )
            session.add(row)
            by_hash[hash_] = row
            added += 1
        key = (data["canonical"], data["kind"], data["unit"])
        previous = current.get(key)
        if previous and previous.data["day"] > data["day"]:
            continue
        if previous is not row:
            if previous:
                previous.is_current = False
            row.is_current = True
            current[key] = row
            activated += 1
    session.flush()
    return {
        "raw_rows_added": len(set(raw) - existing_raw),
        "raw_duplicates_skipped": len(fetched["rows"]) - len(set(raw) - existing_raw),
        "observations_added": len(new_obs),
        "existing_observations_skipped": len(observations) - len(new_obs),
        "references_added": added,
        "references_activated": activated,
        "references_without_active_ingredient": unavailable,
    }


def pricing_coverage(session: Session, now: datetime, *, pantry: bool = False) -> dict:
    pairs = {}
    for recipe in list_recipe_candidates(session):
        for item in recipe.ingredients:
            if not item.is_optional:
                pairs[(item.ingredient.normalized_name, item.unit)] = item
    if pantry:
        for ingredient in session.scalars(select(Ingredient)):
            canonical = CANONICAL.get(ingredient.normalized_name)
            if canonical:
                pairs[(ingredient.normalized_name, canonical["unit"])] = SimpleNamespace(
                    ingredient=ingredient, unit=canonical["unit"]
                )
    counts = Counter()
    priorities = Counter()
    evidence = Counter()
    official = []
    fallback = []
    for (name, unit), item in sorted(pairs.items()):
        price = reference_price(item, "TWD", now=now)
        basis = price_basis(price) if price else "unpriced"
        origin = price.daily_reference or price.observation if price else None
        evidence_class = price_evidence(price) if price else "unpriced"
        category = (
            f"direct_{origin.kind}" if evidence_class == "direct_official" else evidence_class
        )
        evidence[category] += 1
        counts[basis] += 1
        if price and price.daily_reference and basis != "modeled_reference":
            priorities[f"official_{price.daily_reference.kind}"] += 1
            official.append(
                {
                    "canonical": name,
                    "unit": unit,
                    "kind": price.daily_reference.kind,
                    "source": price.daily_reference.source,
                    "day": price.observed_at.date().isoformat(),
                    "evidence_class": evidence_class,
                    "conversion": price.daily_reference.data.get("conversion"),
                }
            )
        else:
            priorities[basis] += 1
        if basis in {"legacy_fallback", "unpriced"}:
            fallback.append({"canonical": name, "unit": unit, "basis": basis})
    current = list(
        session.scalars(
            select(DailyPriceReference)
            .where(DailyPriceReference.is_current.is_(True))
            .options(joinedload(DailyPriceReference.price_record))
        )
    )
    today = (now.astimezone(UTC) + timedelta(hours=8)).date()
    return {
        "required_ingredient_unit_pairs": len(pairs),
        "scope": "active_pantry" if pantry else "required_recipe_pairs",
        "counts": dict(counts),
        "counts_by_evidence": {
            k: evidence[k]
            for k in (
                "direct_retail",
                "direct_wholesale",
                "standard_unit",
                "edible_yield",
                "modeled",
                "category_estimate",
                "synthetic",
                "unpriced",
            )
        },
        "counts_by_priority": {
            k: priorities[k]
            for k in (
                "official_retail",
                "official_wholesale",
                "modeled_reference",
                "legacy_fallback",
                "unpriced",
            )
        },
        "selected_official_prices": official,
        "active_daily_references": len(current),
        "archived_daily_references": session.scalar(
            select(func.count())
            .select_from(DailyPriceReference)
            .where(DailyPriceReference.is_current.is_(False))
        ),
        "stale_or_future_current_references": sum(
            (
                not usable_model(r.price_record, today)
                if r.source == MODEL_SOURCE
                else not 0 <= (today - r.price_record.observed_at.date()).days <= STALE_DAYS
            )
            for r in current
        ),
        "incompatible_official_units": sorted(
            {
                (r.data["canonical"], r.data["unit"])
                for r in current
                if r.data["canonical"] in {name for name, _ in pairs}
                and (r.data["canonical"], r.data["unit"]) not in pairs
            }
        ),
        "fallback_or_unpriced": fallback,
    }


def synchronize(
    *,
    fetch=fetch_json,
    session_factory=None,
    now: datetime | None = None,
    sources: tuple[str, ...] = tuple(PRICE_URLS),
    pages: int = 20,
) -> dict:
    now = now or datetime.now(UTC)
    report = {
        "fetched_at": now.isoformat(),
        "write": session_factory is not None,
        "sources": {},
        "failures": {},
        "policy": POLICY,
    }
    request_times = {}
    for source in sources:
        url = source_url(source, now)
        fetched = fetch_price_source(
            source, url, fetch=fetch, pages=pages, request_times=request_times
        )
        outcome = {
            "fetch_outcome": fetched["error"] or "JSON received",
            "request_count": fetched["http_requests"],
            "page_requests": len(fetched["request_urls"]),
            "payload_bytes_read": fetched["payload_bytes_read"],
            "throttle_wait_seconds": fetched["throttle_wait_seconds"],
            "fetch_policy": fetched["fetch_policy"],
            "complete": fetched["complete"],
            "records_fetched": len(fetched["rows"]),
        }
        report["sources"][source] = outcome
        if fetched["error"] or not fetched["complete"]:
            report["failures"][source] = fetched["error"] or "Bounded fetch incomplete"
        try:
            observations, parsed = parse_prices(source, fetched["rows"], now)
            for row in observations:
                row["source_url"] = url
            references, derived = derive_references(observations, now)
            converted = converted_references(references)
            references += converted
            if not fetched["complete"]:
                references = []  # Never activate an arbitrary partial-market average.
            outcome.update(
                parsed,
                **derived,
                converted_references_produced=len(converted) if fetched["complete"] else 0,
                daily_references_produced=len(references),
                retail_references=sum(r["data"]["kind"] == "retail" for r in references),
                wholesale_references=sum(r["data"]["kind"] == "wholesale" for r in references),
                reference_ingredients=sorted({r["data"]["canonical"] for r in references}),
                newest_reference_date=max((r["data"]["day"] for r in references), default=None),
                oldest_reference_date=min((r["data"]["day"] for r in references), default=None),
                reference_dates=sorted({r["data"]["day"] for r in references}),
            )
            if session_factory:
                with session_factory() as session, session.begin():
                    outcome["database"] = save_source(
                        session, source, url, fetched, observations, references, now
                    )
        except (ValueError, SQLAlchemyError) as error:
            # Driver exceptions may contain connection strings/parameters; log type only.
            report["failures"][source] = type(error).__name__
            outcome["error"] = type(error).__name__
        # Keep logs bounded: counts remain complete, example maps do not grow with catalog size.
        for field in ("unmapped_products", "rejections"):
            if field in outcome:
                outcome[field] = dict(
                    sorted(outcome[field].items(), key=lambda p: (-p[1], p[0]))[:12]
                )
    if session_factory:
        with session_factory() as session:
            report["active_pricing_coverage"] = pricing_coverage(session, now)
    else:
        report["active_pricing_coverage"] = "Unmeasured: audit does not connect to database"
    return report


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="Commit prices; default is no-DB audit"
    )
    parser.add_argument("--expected-host", help="Verified Neon development endpoint hostname")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--sources", nargs="+", choices=tuple(PRICE_URLS))
    parser.add_argument("--pages", type=int, default=20)
    args = parser.parse_args()
    engine = None
    try:
        factory = None
        if args.write:
            settings = get_settings()
            if not settings.sqlalchemy_database_url:
                raise ValueError("DATABASE_URL is required for price writes")
            check_development_target(
                settings.sqlalchemy_database_url,
                args.expected_host or settings.price_sync_expected_host,
            )
            engine = engine_for_url(settings.sqlalchemy_database_url)

            def factory():
                return Session(engine)

        report = synchronize(
            session_factory=factory, sources=tuple(args.sources or PRICE_URLS), pages=args.pages
        )
        output = json.dumps(report, ensure_ascii=False, indent=2, default=str)
        # Railway can reorder separate stdout lines sharing a timestamp. Keep each
        # bounded source report in one event so its counts/provenance stay together.
        for source, outcome in report["sources"].items():
            print(json.dumps({"source": source, **outcome}, ensure_ascii=False, default=str))
        print(
            json.dumps(
                {key: value for key, value in report.items() if key != "sources"},
                ensure_ascii=False,
                default=str,
            )
        )
        if args.report:
            args.report.write_text(output + "\n", encoding="utf-8")
        if report["failures"]:
            raise SystemExit(1)
    except (ValueError, SQLAlchemyError) as error:
        print(json.dumps({"price_sync_error": type(error).__name__}), file=sys.stderr)
        raise SystemExit(1) from None
    finally:
        if engine:
            engine.dispose()


if __name__ == "__main__":
    main()
