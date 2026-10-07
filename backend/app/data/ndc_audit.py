"""Bounded NDC availability research, never a price importer or database writer."""

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener

from app.data.ingestion.cli import MAX_BYTES, FetchThrottle, OfficialRedirect

URLS = (
    "https://price.ndc.gov.tw/p/zh_tw/price_list/077db183-3085-41c8-a371-cfe7791ad4c7",
    "https://price.ndc.gov.tw/p/zh_tw/price_map",
    "https://price.ndc.gov.tw/p/zh_tw/necessities",
)


class DownloadLinks(HTMLParser):
    """Discover published resource links; do not scrape rendered product prices."""

    def __init__(self, url):
        super().__init__()
        self.url = url
        self.links = set()

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href", "")
        url = urljoin(self.url, href)
        parts = urlsplit(url)
        if (
            tag == "a"
            and parts.scheme == "https"
            and parts.hostname == "price.ndc.gov.tw"
            and parts.path.lower().endswith((".xml", ".json", ".csv", ".ods", ".xlsx"))
        ):
            self.links.add(url)


def archive_bytes(directory: Path, payload: bytes, suffix: str) -> str:
    """Keep immutable, content-addressed research evidence outside version control."""
    directory.mkdir(parents=True, exist_ok=True)
    filename = hashlib.sha256(payload).hexdigest() + suffix
    path = directory / filename
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError("Existing research snapshot failed integrity verification")
    else:
        path.write_bytes(payload)
    return filename


def audit_ndc(*, snapshot_dir: Path | None = None, opener=None) -> dict:
    throttle = FetchThrottle(max_requests=12)
    reports = []
    for url in URLS:
        outcome = {"url": url, "status": None, "price_rows": None}
        reports.append(outcome)
        raw = b""
        try:
            throttle.before_request(url)
            request = Request(
                url,
                headers={
                    "User-Agent": "CraveWise official-data audit (https://github.com/Valtern/Cravewise)",
                    "Accept": "application/xml, application/json, text/html",
                    "Accept-Encoding": "identity",
                },
            )
            client = opener or build_opener(OfficialRedirect(throttle))
            with client.open(request, timeout=15) as response:
                raw = response.read(MAX_BYTES + 1)
                outcome.update(
                    status=response.status,
                    final_url=response.geturl(),
                    content_type=response.headers.get("Content-Type", ""),
                )
            if len(raw) > MAX_BYTES:
                raise ValueError("NDC document exceeds response-size bound")
            if "html" in outcome["content_type"].lower():
                links = DownloadLinks(outcome["final_url"])
                links.feed(raw.decode("utf-8-sig"))
                outcome["structured_resource_links"] = sorted(links.links)[:20]
                outcome["availability"] = "HTML only; no product-price parsing attempted"
            else:
                outcome["availability"] = "Document received; format/semantics require review"
        except HTTPError as error:
            outcome.update(status=error.code, availability="HTTP error; no usable price data")
            try:
                if error.fp is not None:
                    raw = error.read(MAX_BYTES + 1)
            except OSError:
                outcome["error_body_read"] = "failed"
            finally:
                error.close()
        except (URLError, OSError, ValueError) as error:
            outcome.update(error=type(error).__name__, availability="No usable price data")
        outcome.update(payload_bytes_read=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        if snapshot_dir and len(raw) <= MAX_BYTES:
            outcome["snapshot_file"] = archive_bytes(snapshot_dir, raw, ".response")
    report = {
        "fetched_at": datetime.now(UTC).isoformat(),
        "write": False,
        "database_access": False,
        "request_count": throttle.requests,
        "payload_bytes_read": sum(r["payload_bytes_read"] for r in reports),
        "throttle_wait_seconds": round(throttle.wait_seconds, 3),
        "fetch_policy": {
            "minimum_host_interval_seconds": 2,
            "max_http_requests": 12,
            "max_attempts_per_endpoint": 1,
            "timeout_seconds": 15,
            "max_response_bytes": MAX_BYTES,
            "max_redirects": OfficialRedirect.max_redirections,
        },
        "documents": reports,
        "mapped_ingredients": [],
        "usable_price_references": 0,
        "products_package_units_freshness": "Unmeasured: no structured price parser activated",
        "coverage_improvement": "Unmeasured; no NDC prices eligible for activation",
    }
    if snapshot_dir:
        payload = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
        report["manifest_file"] = archive_bytes(snapshot_dir, payload, ".json")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-existing", action="store_true", help="Also audit existing feeds")
    parser.add_argument(
        "--snapshot-dir",
        type=Path,
        help="Immutable local research bodies/metadata; never an operational import",
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    print(
        json.dumps(
            {"ndc_availability_audit": audit_ndc(snapshot_dir=args.snapshot_dir)},
            ensure_ascii=False,
        )
    )
    if args.include_existing:
        from app.data.price_sync import synchronize

        existing = synchronize()  # No session factory: no database connection or writes.
        for source, outcome in existing["sources"].items():
            print(json.dumps({"source": source, **outcome}, ensure_ascii=False, default=str))
        print(json.dumps({k: v for k, v in existing.items() if k != "sources"}, default=str))
        if existing["failures"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
