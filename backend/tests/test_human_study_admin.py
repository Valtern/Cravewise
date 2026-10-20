"""Local dashboard startup must explain setup failures without leaking secrets."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ADMIN = Path(__file__).resolve().parents[2] / "study/admin"


def test_missing_config_exits_with_setup_hint_without_starting_dashboard(tmp_path):
    env = {**os.environ, "LOCALAPPDATA": str(tmp_path)}
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(ADMIN / "server.py")],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=10,
        check=False,
    )
    assert result.returncode == 1
    assert "No saved study credentials found" in result.stderr
    assert str(tmp_path / "CraveWiseStudy/config.bin") in result.stderr
    assert "study/OPERATIONS.md" in result.stderr
    assert "Traceback" not in result.stderr
    assert "local key dashboard:" not in result.stdout
    assert not (tmp_path / "CraveWiseStudy/config.bin").exists()


@pytest.mark.skipif(os.name != "nt", reason="Actual Windows user-bound DPAPI")
def test_current_windows_user_can_load_encrypted_config(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("study_admin_config_test", ADMIN / "config.py")
    config = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    expected = {"url": "https://example.test", "admin": "a" * 48, "worker": "b" * 48}
    target = config.config_path()
    target.parent.mkdir()
    target.write_bytes(config.protect(json.dumps(expected).encode()))
    assert config.load_config() == expected


@pytest.mark.skipif(os.name != "nt", reason="Actual Windows user-bound DPAPI")
def test_corrupt_credentials_exit_without_echoing_file_contents(tmp_path):
    target = tmp_path / "CraveWiseStudy/config.bin"
    target.parent.mkdir()
    target.write_bytes(b"private-credential-canary")
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(ADMIN / "server.py")],
        env={**os.environ, "LOCALAPPDATA": str(tmp_path)},
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=10,
        check=False,
    )
    assert result.returncode == 1
    assert "could not be decrypted or decoded" in result.stderr
    assert "Traceback" not in result.stderr
    assert "private-credential-canary" not in result.stdout + result.stderr
