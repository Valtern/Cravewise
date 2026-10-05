"""Explicit bounded fetch/audit, staging and curated append-only promotion."""

import argparse
import json
import re
import string
import sys
import time
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.data.ingestion.parsers import PRICE_URLS, Batch, parse_meals, parse_prices
from app.data.ingestion.storage import Promotion, promote, stage_batch
from app.data.seed_catalog import check_development_target

HOSTS = {"www.themealdb.com", "newdatacenter.taichung.gov.tw", "data.moa.gov.tw"}
MAX_BYTES = 8_000_000


class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https" or urlsplit(newurl).hostname not in HOSTS:
            raise ValueError("Refuse redirect outside official HTTPS API hosts")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_json(url: str) -> object:
    """Two attempts, 15-second socket timeout and 8MB limit; never log keyed URLs."""
    if urlsplit(url).scheme != "https" or urlsplit(url).hostname not in HOSTS:
        raise ValueError("Use official HTTPS API hosts only")
    for attempt in range(2):
        try:
            request = Request(url, headers={"User-Agent": "CraveWise explicit research importer/1"})
            with build_opener(OfficialRedirect()).open(request, timeout=15) as response:
                raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("API response exceeds 8MB bound")
            return json.loads(raw.decode("utf-8-sig"), parse_float=Decimal)
        except (HTTPError, URLError, TimeoutError, OSError) as error:
            if attempt:
                status = error.code if isinstance(error, HTTPError) else type(error).__name__
                raise ValueError(f"Official source request failed ({status})") from None
            time.sleep(0.5)
    raise AssertionError("Unreachable")


def fetch_batch(key: str, *, fetch=fetch_json, now: datetime | None = None) -> tuple[Batch, dict]:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,200}", key):
        raise ValueError("Invalid TheMealDB key format")
    now = now or datetime.now(UTC)
    batch, payloads = Batch(), []
    for letter in string.ascii_lowercase:
        url = f"https://www.themealdb.com/api/json/v1/{key}/search.php?f={letter}"
        provenance = f"https://www.themealdb.com/api/json/v1/{{API_KEY}}/search.php?f={letter}"
        try:
            payloads.append((provenance, fetch(url)))
        except ValueError as error:
            batch.failures[f"themealdb:{letter}"] = str(error)
        if fetch is fetch_json:
            time.sleep(0.2)
    try:
        batch.recipes, batch.reports["themealdb"] = parse_meals(payloads, now)
    except ValueError as error:
        batch.failures["themealdb:parse"] = str(error)
    for source, url in PRICE_URLS.items():
        try:
            prices, report = parse_prices(source, fetch(url), now)
            batch.prices.extend(prices)
            batch.reports[source] = report
        except ValueError as error:
            batch.failures[source] = str(error)
    return batch, batch.audit(now)


def main() -> None:
    # Windows redirection otherwise inherits a legacy code page and loses source text.
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("audit", "stage", "promote"))
    parser.add_argument(
        "--write", action="store_true", help="Commit staging/promotion; default dry-run"
    )
    parser.add_argument(
        "--expected-host", help="Verified DEVELOPMENT host; mandatory for PostgreSQL"
    )
    parser.add_argument("--report", type=Path, help="Write an audit report, never raw API dumps")
    parser.add_argument("--selection", type=Path, help="Reviewed promotion JSON file")
    parser.add_argument(
        "--allow-partial", action="store_true", help="Stage usable sources despite failures"
    )
    parser.add_argument("--allow-stale-prices", action="store_true")
    args = parser.parse_args()
    try:
        settings = get_settings()
        if args.action == "audit":
            if args.write:
                raise ValueError("Audit is always a dry-run")
            batch, report = fetch_batch(settings.themealdb_api_key)
        else:
            url = settings.sqlalchemy_database_url
            if not url:
                raise ValueError("Configure a migrated local/development database")
            check_development_target(url, args.expected_host)
            with Session(engine_for_url(url)) as session, session.begin():
                if args.action == "stage":
                    batch, report = fetch_batch(settings.themealdb_api_key)
                    if batch.failures and args.write and not args.allow_partial:
                        raise ValueError(
                            "Source failures; refuse partial writes without --allow-partial"
                        )
                    report["database_plan"] = stage_batch(session, batch, dry_run=not args.write)
                else:
                    if not args.selection:
                        raise ValueError("Promotion requires a reviewed --selection JSON")
                    selection = Promotion.model_validate_json(
                        args.selection.read_text(encoding="utf-8")
                    )
                    report = promote(
                        session,
                        selection,
                        dry_run=not args.write,
                        allow_stale_prices=args.allow_stale_prices,
                    )
            report["dry_run"] = not args.write
        rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.report:
            args.report.write_text(rendered, encoding="utf-8")
        print(rendered)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Ingestion failed: {error}\n")
    except SQLAlchemyError:
        parser.exit(
            1, "Database operation failed; transaction rolled back (credentials redacted)\n"
        )


if __name__ == "__main__":
    main()
