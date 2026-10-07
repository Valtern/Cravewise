import io
import json
from unittest.mock import patch
from urllib.error import HTTPError

import pytest

from app.data.ingestion.parsers import PRICE_URLS
from app.data.ndc_audit import DownloadLinks, archive_bytes, audit_ndc


class Response(io.BytesIO):
    status = 200
    headers = {"Content-Type": "text/html;charset=UTF-8"}

    def geturl(self):
        return "https://price.ndc.gov.tw/p/zh_tw/necessities"


class ResearchClient:
    def open(self, request, timeout):
        assert timeout == 15
        if "necessities" not in request.full_url:
            raise HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(b"research denied"))
        return Response(b'<a href="/public/review.xlsx">XLSX</a><p>Not licensed for activation</p>')


def test_bounded_failed_research_preserves_snapshots_without_operational_prices(tmp_path):
    with patch("app.data.ndc_audit.FetchThrottle.before_request"):
        first = audit_ndc(snapshot_dir=tmp_path, opener=ResearchClient())
        existing = {
            p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.glob("*.response")
        }
        second = audit_ndc(snapshot_dir=tmp_path, opener=ResearchClient())
    assert first["write"] is False and first["database_access"] is False
    assert first["usable_price_references"] == second["usable_price_references"] == 0
    assert not first["mapped_ingredients"] and "ndc" not in PRICE_URLS
    assert [r["status"] for r in first["documents"]] == [403, 403, 200]
    assert first["documents"][-1]["structured_resource_links"] == [
        "https://price.ndc.gov.tw/public/review.xlsx"
    ]
    assert existing == {
        p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.glob("*.response")
    }
    manifest = json.loads((tmp_path / first["manifest_file"]).read_text(encoding="utf8"))
    assert manifest["documents"][0]["sha256"] + ".response" in existing


def test_existing_snapshot_corruption_is_not_overwritten(tmp_path):
    filename = archive_bytes(tmp_path, b"original evidence", ".response")
    path = tmp_path / filename
    path.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="integrity"):
        archive_bytes(tmp_path, b"original evidence", ".response")
    assert path.read_bytes() == b"corrupt"


def test_resource_discovery_never_accepts_nonofficial_or_insecure_downloads():
    links = DownloadLinks("https://price.ndc.gov.tw/p/zh_tw/necessities")
    links.feed(
        '<a href="/file.ods">ok</a><a href="https://unrelated.example/file.xml">no</a><a href="http://price.ndc.gov.tw/file.csv">no</a>'
    )
    assert links.links == {"https://price.ndc.gov.tw/file.ods"}
