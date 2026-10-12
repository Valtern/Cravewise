"""Offline transport behavior: request timing, budgets, retry advice and research safety."""

import io
import json
from datetime import UTC, datetime
from urllib.error import HTTPError

import pytest

from app.data import ndc_audit
from app.data.ingestion import cli
from app.data.ingestion.parsers import PRICE_URLS
from app.data.price_sync import synchronize


@pytest.fixture
def clock(monkeypatch):
    class Clock:
        at = 0.0
        waits = []

        def sleep(self, seconds):
            self.waits.append(seconds)
            self.at += seconds

    clock = Clock()
    monkeypatch.setattr(cli.time, "monotonic", lambda: clock.at)
    monkeypatch.setattr(cli.time, "sleep", clock.sleep)
    return clock


class Response(io.BytesIO):
    status = 200
    headers = {"Content-Type": "application/json"}

    def __init__(self, body, url="https://price.ndc.gov.tw/p/zh_tw/index"):
        super().__init__(body)
        self.url = url

    def geturl(self):
        return self.url


def test_price_sources_share_host_interval_and_count_body_bytes(monkeypatch, clock):
    calls = []

    class Opener:
        def open(self, request, timeout):
            calls.append((request.full_url, clock.at, timeout))
            return Response(b"[]")

    monkeypatch.setattr(cli, "build_opener", lambda *args: Opener())
    timing = {}
    first = cli.fetch_price_source("moa-trade", PRICE_URLS["moa-trade"], request_times=timing)
    second = cli.fetch_price_source("moa-rice", PRICE_URLS["moa-rice"], request_times=timing)
    assert [c[1] for c in calls] == [0, 2]
    assert all(c[2] == 15 for c in calls)
    assert first["http_requests"] == second["http_requests"] == 1
    assert second["payload_bytes_read"] == 2
    assert second["throttle_wait_seconds"] == 2


def test_pagination_is_throttled_and_stops_at_bound(monkeypatch, clock):
    calls = []

    class Opener:
        def open(self, request, timeout):
            calls.append(clock.at)
            return Response(json.dumps([{"page": len(calls)}] * 1000).encode())

    monkeypatch.setattr(cli, "build_opener", lambda *args: Opener())
    result = cli.fetch_price_source("moa-trade", PRICE_URLS["moa-trade"], pages=3)
    assert calls == [0, 2, 4]
    assert len(result["rows"]) == 3000 and not result["complete"]
    assert result["fetch_policy"]["max_http_requests"] == 6


def test_retry_after_is_respected_and_retries_are_bounded(monkeypatch, clock):
    calls = []

    class Opener:
        def open(self, request, timeout):
            calls.append(clock.at)
            raise HTTPError(
                request.full_url, 429, "private", {"Retry-After": "7"}, io.BytesIO(b"busy")
            )

    monkeypatch.setattr(cli, "build_opener", lambda *args: Opener())
    result = cli.fetch_price_source("moa-rice", PRICE_URLS["moa-rice"])
    assert calls == [0, 7] and clock.waits == [7]
    assert result["http_requests"] == 2 and result["payload_bytes_read"] == 8
    assert result["error"] == "Official source request failed (429)"


@pytest.mark.parametrize("advice", ["31", "invalid", "NaN", "Infinity"])
def test_excessive_or_invalid_retry_advice_defers_source(monkeypatch, clock, advice):
    calls = []

    class Opener:
        def open(self, request, timeout):
            calls.append(clock.at)
            raise HTTPError(request.full_url, 503, "private", {"Retry-After": advice}, None)

    monkeypatch.setattr(cli, "build_opener", lambda *args: Opener())
    result = cli.fetch_price_source("moa-rice", PRICE_URLS["moa-rice"])
    assert calls == [0] and not clock.waits and not result["complete"]
    assert "defer source" in result["error"]


def test_redirects_consume_the_same_source_request_budget(clock):
    throttle = cli.FetchThrottle(max_requests=2)
    url = PRICE_URLS["moa-rice"]
    throttle.before_request(url)
    cli.OfficialRedirect(throttle).redirect_request(cli.Request(url), None, 302, "", {}, url)
    with pytest.raises(ValueError, match="budget exhausted"):
        throttle.before_request(url)
    assert throttle.requests == 2 and clock.waits == [2]


def test_rate_limited_source_failure_does_not_block_other_sources(monkeypatch, clock):
    rice = {"CityName": "10017", "pt_date_day": "115.10.5", "pt_1japt_price": "51.33"}

    class Opener:
        def open(self, request, timeout):
            if "FarmTransData" in request.full_url:
                raise HTTPError(request.full_url, 429, "private", {"Retry-After": "60"}, None)
            return Response(json.dumps([rice]).encode())

    monkeypatch.setattr(cli, "build_opener", lambda *args: Opener())
    result = synchronize(sources=("moa-trade", "moa-rice"), now=datetime(2026, 10, 5, tzinfo=UTC))
    assert result["write"] is False
    assert set(result["failures"]) == {"moa-trade"}
    assert result["sources"]["moa-rice"]["daily_references_produced"] == 1


def test_ndc_audit_reports_permanent_denial_without_retry_or_database(monkeypatch, clock):
    calls = []

    class Opener:
        def open(self, request, timeout):
            calls.append(clock.at)
            raise HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(b"denied"))

    monkeypatch.setattr(ndc_audit, "build_opener", lambda *args: Opener())
    result = ndc_audit.audit_ndc()
    assert calls == [0, 2, 4]
    assert result["payload_bytes_read"] == 18 and result["request_count"] == 3
    assert all(r["status"] == 403 and r["price_rows"] is None for r in result["documents"])
    assert result["write"] is result["database_access"] is False
    assert result["usable_price_references"] == 0 and not result["mapped_ingredients"]


def test_ndc_html_download_discovery_never_treats_range_text_as_observations(monkeypatch, clock):
    # Representative current DOM: empty catalog and non-resource download controls.
    body = (
        '共 0 筆結果 <a href="javascript:void(0)">下載XML檔</a>'
        '<a href="/p/zh_tw/price_map">歷史價格</a> 價格區間'
    ).encode()

    class Opener:
        def open(self, request, timeout):
            response = Response(body)
            response.headers = {"Content-Type": "text/html; charset=utf-8"}
            return response

    monkeypatch.setattr(ndc_audit, "build_opener", lambda *args: Opener())
    result = ndc_audit.audit_ndc()
    assert all(r["structured_resource_links"] == [] for r in result["documents"])
    assert result["usable_price_references"] == 0
    assert "Unmeasured" in result["products_package_units_freshness"]


def test_unreadable_http_error_body_does_not_escape_source_isolation(monkeypatch, clock):
    class BrokenBody(io.BytesIO):
        def read(self, size):
            raise TimeoutError("Error body stalled")

    class Opener:
        def open(self, request, timeout):
            raise HTTPError(request.full_url, 403, "Forbidden", {}, BrokenBody())

    monkeypatch.setattr(cli, "build_opener", lambda *args: Opener())
    monkeypatch.setattr(ndc_audit, "build_opener", lambda *args: Opener())
    result = cli.fetch_price_source("moa-rice", PRICE_URLS["moa-rice"])
    assert result["error"] == "Official source request failed (403)"
    assert len(ndc_audit.audit_ndc()["documents"]) == 3


@pytest.mark.parametrize("recovers", [True, False])
def test_price_timeout_retry_has_more_time_but_same_attempt_bound(monkeypatch, clock, recovers):
    timeouts = []

    class Opener:
        def open(self, request, timeout):
            timeouts.append(timeout)
            if len(timeouts) == 1 or not recovers:
                raise TimeoutError("Upstream response stalled")
            return Response(b"[]")

    monkeypatch.setattr(cli, "build_opener", lambda *args: Opener())
    result = cli.fetch_price_source("moa-trade", PRICE_URLS["moa-trade"])
    assert timeouts == [15, 30]
    assert result["http_requests"] == 2
    assert result["fetch_policy"]["retry_timeout_seconds"] == 30
    assert result["complete"] is recovers
    assert result["error"] == (
        None if recovers else "Official source request failed (TimeoutError/TimeoutError)"
    )


@pytest.mark.parametrize("retry_timeout", [14, 31])
def test_retry_timeout_cannot_reduce_or_exceed_bound(retry_timeout):
    with pytest.raises(ValueError, match="Retry timeout"):
        cli.fetch_json(PRICE_URLS["moa-trade"], retry_timeout=retry_timeout)
