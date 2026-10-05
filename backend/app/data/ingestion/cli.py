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
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.data.ingestion.parsers import PRICE_URLS, Batch, parse_meals, parse_prices
from app.data.ingestion.storage import Promotion, promote, stage_batch
from app.data.ingestion.wikibooks import DEFAULT_TITLES, parse_wikibooks, revision_url
from app.data.seed_catalog import check_development_target

HOSTS = {
    "www.themealdb.com",
    "en.wikibooks.org",
    "newdatacenter.taichung.gov.tw",
    "datacenter.taichung.gov.tw",
    "data.moa.gov.tw",
}
MAX_BYTES = 8_000_000


class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urlsplit(newurl)
        if (
            parts.scheme != "https"
            or parts.hostname not in HOSTS
            or parts.username
            or parts.password
        ):
            raise ValueError("Refuse redirect outside official HTTPS API hosts")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_json(url: str, *, timeout: int = 15) -> object:
    """Two attempts, 15-second socket timeout and 8MB limit; never log keyed URLs."""
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in HOSTS or parts.username or parts.password:
        raise ValueError("Use official HTTPS API hosts only")
    if not 1 <= timeout <= 30:
        raise ValueError("Timeout must be between 1 and 30 seconds")
    for attempt in range(2):
        try:
            request = Request(
                url,
                headers={
                    "User-Agent": "CraveWise/0.1 explicit data audit (https://github.com/Valtern/Cravewise)",
                    "Accept": "application/json",
                    "Accept-Encoding": "identity",
                },
            )
            with build_opener(OfficialRedirect()).open(request, timeout=timeout) as response:
                raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("API response exceeds 8MB bound")
            return json.loads(raw.decode("utf-8-sig"), parse_float=Decimal)
        except (HTTPError, URLError, TimeoutError, OSError) as error:
            retryable = not isinstance(error, HTTPError) or error.code in {429, 500, 502, 503, 504}
            if attempt or not retryable:
                if isinstance(error, HTTPError):
                    status = error.code
                else:
                    cause = error.reason if isinstance(error, URLError) else error
                    status = f"{type(error).__name__}/{type(cause).__name__}"
                raise ValueError(f"Official source request failed ({status})") from None
            time.sleep(0.5)
    raise AssertionError("Unreachable")


def price_page_url(url: str, offset: int) -> str:
    parts = urlsplit(url)
    params = dict(parse_qsl(parts.query)) | {"$top": "1000", "$skip": str(offset)}
    return urlunsplit(parts._replace(query=urlencode(params)))


def fetch_price_source(source: str, url: str, *, fetch=fetch_json, pages: int = 3) -> dict:
    """One isolated source; partial rows are preserved but never called complete."""
    if source not in PRICE_URLS or not 1 <= pages <= 20:
        raise ValueError("Invalid price source/page bound")
    result = {"rows": [], "request_urls": [], "complete": False, "error": None}
    previous = None
    try:
        for index in range(pages if source.startswith("moa-") else 1):
            page_url = price_page_url(url, index * 1000) if source.startswith("moa-") else url
            result["request_urls"].append(page_url)
            page = fetch(page_url)
            if not isinstance(page, list) or len(page) > 20000:
                raise ValueError("Expected bounded government row array")
            if index and page == previous:
                raise ValueError("Endpoint repeats page; pagination not honored")
            result["rows"].extend(page)
            previous = page
            if len(page) < 1000 or source == "taichung":
                result["complete"] = True
                break
            if len(page) > 1000:
                break
    except ValueError as error:
        result["error"] = str(error)
    return result


def fetch_batch(
    key: str,
    *,
    fetch=fetch_json,
    now: datetime | None = None,
    sources: tuple[str, ...] = ("themealdb", "wikibooks", *PRICE_URLS),
    wikibooks_titles: tuple[str, ...] = DEFAULT_TITLES,
    price_urls: dict[str, str] | None = None,
    price_pages: int = 3,
) -> tuple[Batch, dict]:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,200}", key):
        raise ValueError("Invalid TheMealDB key format")
    now = now or datetime.now(UTC)
    if not 1 <= price_pages <= 10 or not set(sources) <= {"themealdb", "wikibooks", *PRICE_URLS}:
        raise ValueError("Invalid bounded source selection/pages")
    urls = PRICE_URLS | (price_urls or {})
    if not set(urls) <= set(PRICE_URLS):
        raise ValueError("Unknown price source override")
    batch, payloads = Batch(), []
    for letter in string.ascii_lowercase if "themealdb" in sources else ():
        url = f"https://www.themealdb.com/api/json/v1/{key}/search.php?f={letter}"
        provenance = f"https://www.themealdb.com/api/json/v1/{{API_KEY}}/search.php?f={letter}"
        try:
            payloads.append((provenance, fetch(url)))
        except ValueError as error:
            batch.failures[f"themealdb:{letter}"] = str(error)
        if fetch is fetch_json:
            time.sleep(0.2)
    if "themealdb" in sources:
        try:
            batch.recipes, batch.reports["themealdb"] = parse_meals(payloads, now)
        except ValueError as error:
            batch.failures["themealdb:parse"] = str(error)
    if "wikibooks" in sources:
        try:
            url = revision_url(wikibooks_titles)
            recipes, report = parse_wikibooks(fetch(url), now, url)
            batch.recipes.extend(recipes)
            batch.reports["wikibooks"] = report
        except ValueError as error:
            batch.failures["wikibooks"] = str(error)
    for source, url in urls.items():
        if source not in sources:
            continue
        fetched = fetch_price_source(source, url, fetch=fetch, pages=price_pages)
        rows = fetched["rows"]
        if fetched["error"]:
            batch.failures[source] = fetched["error"]
        try:
            if not rows and fetched["error"]:
                continue
            prices, report = parse_prices(source, rows, now)
            for price in prices:
                price["source_url"] = url
            report.update(
                request_urls=fetched["request_urls"],
                request_success=not bool(fetched["error"]),
                truncated=not fetched["complete"],
            )
            batch.prices.extend(prices)
            batch.reports[source] = report
        except ValueError as error:
            batch.failures[source] = str(error)
    audit = batch.audit(now)
    audit["selected_sources"] = list(sources)
    return batch, audit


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
    parser.add_argument("--sources", nargs="+", choices=("themealdb", "wikibooks", *PRICE_URLS))
    parser.add_argument(
        "--wikibooks-title", action="append", help="Explicit Cookbook title; at most 20"
    )
    parser.add_argument(
        "--price-url", action="append", default=[], help="Official SOURCE=HTTPS_URL override"
    )
    parser.add_argument("--price-pages", type=int, default=3, help="MOA pages of 1000 rows (1–10)")
    args = parser.parse_args()
    try:
        settings = get_settings()
        overrides = dict(item.split("=", 1) for item in args.price_url)
        options = {"price_urls": overrides, "price_pages": args.price_pages}
        if args.sources:
            options["sources"] = tuple(args.sources)
        if args.wikibooks_title:
            options["wikibooks_titles"] = tuple(args.wikibooks_title)
        if args.action == "audit":
            if args.write:
                raise ValueError("Audit is always a dry-run")
            batch, report = fetch_batch(settings.themealdb_api_key, **options)
        else:
            url = settings.sqlalchemy_database_url
            if not url:
                raise ValueError("Configure a migrated local/development database")
            check_development_target(url, args.expected_host)
            with Session(engine_for_url(url)) as session, session.begin():
                if args.action == "stage":
                    batch, report = fetch_batch(settings.themealdb_api_key, **options)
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
