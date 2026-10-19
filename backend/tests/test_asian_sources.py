"""Deterministic source fixtures and local cache boundaries; no live scraping."""

import hashlib
import json

import pytest

from research.asian_catalog import acquire_japan, acquire_korea
from research.asian_catalog.acquire_china import REVISION, extract, source_target


@pytest.mark.parametrize(
    "path",
    [
        "../outside.md",
        "/outside.md",
        "C:/outside.md",
        r"dishes\outside.md",
        "dishes/../outside.md",
        "dishes//outside.md",
    ],
)
def test_source_cache_rejects_paths_outside_its_explicit_directory(tmp_path, path):
    with pytest.raises(ValueError, match="source path"):
        source_target(tmp_path, path)


def test_source_cache_keeps_native_paths_under_the_explicit_output(tmp_path):
    assert (
        source_target(tmp_path, "dishes/vegetable/测试.md")
        == (tmp_path / "originals" / "dishes" / "vegetable" / "测试.md").resolve()
    )


def test_chinese_extraction_preserves_source_sections_actions_and_pin():
    raw = (
        "# 测试的做法\n\nSource introduction.\n\n## 必备原料\n\n- 水\n"
        "\n## 计算\n\n- 水 100ml\n\n## 操作\n\n### Preparation\n\n"
        "1. Heat water.\n  - Keep the lid on.\n\n### Cooking\n\n1. Boil for 5 minutes.\n"
        "\n## 附加内容\n\nPreserve this warning.\n"
    ).encode()
    candidate = extract(raw, "dishes/vegetable/测试.md")
    assert candidate["name"] == "测试"
    assert candidate["raw_markdown"] == raw.decode()
    assert candidate["raw_sha256"] == hashlib.sha256(raw).hexdigest()
    assert candidate["revision_id"] == REVISION
    assert candidate["license_url"].endswith(f"/{REVISION}/LICENSE")
    assert candidate["professional_credentials_verified"] is False
    assert [group["heading"] for group in candidate["method_groups"]] == ["Preparation", "Cooking"]
    assert candidate["method_groups"][0]["actions"] == ["1. Heat water.\n  - Keep the lid on."]
    assert candidate["quantity_rows"] == ["水 100ml"]
    assert candidate["notes_markdown"] == "Preserve this warning."


def test_japanese_offline_cache_rejects_changed_pinned_bytes(tmp_path):
    url = "https://www.maff.go.jp/source.html"
    raw = b"<html>original source</html>"
    (tmp_path / (hashlib.sha256(url.encode()).hexdigest() + ".html")).write_bytes(raw + b"changed")
    (tmp_path / "manifest.json").write_text(
        json.dumps({url: {"sha256": hashlib.sha256(raw).hexdigest()}})
    )
    with pytest.raises(ValueError, match="Changed cached bytes"):
        acquire_japan.Cache(tmp_path, offline=True).fetch(url)


def test_japanese_acquisition_bounds_document_bytes_before_saving(tmp_path, monkeypatch):
    class OversizedResponse:
        headers = {"Content-Type": "text/html"}
        url = "https://www.maff.go.jp/source.html"

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, size=-1):
            return b"x" * 3_000_001

    monkeypatch.setattr(acquire_japan, "urlopen", lambda *args, **kwargs: OversizedResponse())
    monkeypatch.setattr(acquire_japan.time, "sleep", lambda _: None)
    monkeypatch.setattr(acquire_japan, "dump", lambda *args: None)
    with pytest.raises(ValueError, match="byte limit"):
        acquire_japan.Cache(tmp_path, offline=False).fetch(OversizedResponse.url)
    assert not list(tmp_path.glob("*.html"))


def test_korean_offline_cache_requires_a_pinned_manifest_entry(tmp_path):
    (tmp_path / "recipe.html").write_bytes(b"<html>unregistered cache</html>")
    (tmp_path / "hansik-manifest.json").write_text(json.dumps({"files": []}))
    with pytest.raises(ValueError, match="pinned"):
        acquire_korea.capture(tmp_path, "recipe.html", acquire_korea.BASE, download=False)
