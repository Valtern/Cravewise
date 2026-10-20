"""Local dashboard startup must explain setup failures without leaking secrets."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ADMIN = Path(__file__).resolve().parents[2] / "study/admin"


@pytest.fixture
def isolated_admin(tmp_path_factory):
    admin = tmp_path_factory.mktemp("study-admin") / "study/admin"
    admin.mkdir(parents=True)
    for name in ("config.py", "server.py"):
        shutil.copyfile(ADMIN / name, admin / name)
    return admin


def config_module(admin):
    spec = importlib.util.spec_from_file_location("study_admin_config_test", admin / "config.py")
    config = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config)
    return config


def test_missing_config_exits_with_setup_hint_without_starting_dashboard(tmp_path, isolated_admin):
    env = {**os.environ, "LOCALAPPDATA": str(tmp_path)}
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(isolated_admin / "server.py")],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=10,
        check=False,
    )
    assert result.returncode == 1
    assert "No saved study credentials found" in result.stderr
    assert str(isolated_admin.parent / ".sites-runtime/admin-config.bin") in result.stderr
    assert "study/OPERATIONS.md" in result.stderr
    assert "Traceback" not in result.stderr
    assert "local key dashboard:" not in result.stdout
    assert not (tmp_path / "CraveWiseStudy/config.bin").exists()


@pytest.mark.skipif(os.name != "nt", reason="Actual Windows user-bound DPAPI")
def test_current_windows_user_can_load_encrypted_config(tmp_path, monkeypatch, isolated_admin):
    config = config_module(isolated_admin)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    expected = {"url": "https://example.test", "admin": "a" * 48, "worker": "b" * 48}
    config.write_encrypted_config(config.protect(json.dumps(expected).encode()))
    assert config.load_config() == expected


@pytest.mark.skipif(os.name != "nt", reason="Actual Windows user-bound DPAPI")
def test_corrupt_credentials_exit_without_echoing_file_contents(tmp_path, isolated_admin):
    target = isolated_admin.parent / ".sites-runtime/admin-config.bin"
    target.parent.mkdir()
    target.write_bytes(b"private-credential-canary")
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(isolated_admin / "server.py")],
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


def test_config_location_does_not_depend_on_environment_or_working_directory(
    tmp_path, monkeypatch, isolated_admin
):
    config = config_module(isolated_admin)
    expected = isolated_admin.parent / ".sites-runtime/admin-config.bin"
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    assert config.config_path() == expected
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "different-profile"))
    assert config.config_path() == expected


@pytest.mark.skipif(os.name != "nt", reason="Actual Windows user-bound DPAPI")
def test_legacy_credentials_survive_new_process_with_different_profile_environment(
    tmp_path, monkeypatch, isolated_admin
):
    config = config_module(isolated_admin)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "legacy-profile"))
    expected = {"url": "https://example.test", "admin": "a" * 48, "worker": "b" * 48}
    legacy = Path(os.environ["LOCALAPPDATA"]) / "CraveWiseStudy/config.bin"
    legacy.parent.mkdir(parents=True)
    encrypted = config.protect(json.dumps(expected).encode())
    legacy.write_bytes(encrypted)
    assert config.load_config() == expected
    assert config.config_path().read_bytes() == encrypted
    legacy.unlink()
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from config import load_config; "
            "assert load_config()['url'] == 'https://example.test'; print('loaded')",
        ],
        cwd=tmp_path,
        env={
            **os.environ,
            "LOCALAPPDATA": str(tmp_path / "new-profile"),
            "PYTHONPATH": str(isolated_admin),
        },
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "loaded"
