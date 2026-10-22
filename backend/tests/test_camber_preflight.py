"""Synthetic CLI responses only; no provider jobs, account records or tokens."""

import importlib.util
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ADMIN = Path(__file__).resolve().parents[2] / "study/admin"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows-to-WSL argument transport")
def test_actual_wsl_argument_transport_preserves_metadata_arguments(monkeypatch):
    wsl = shutil.which("wsl.exe")
    if not wsl:
        pytest.skip("WSL is not installed")
    spec = importlib.util.spec_from_file_location(
        "camber_wsl_transport", ADMIN / "camber_status.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.shutil, "which", lambda name: wsl if name == "wsl.exe" else None)
    prefix = module.cli_command()
    # Exercise the actual Windows/WSL transport without Camber, credentials or
    # network access. Default WSL parsing previously swallowed all CLI arguments.
    prefix[-2] = 'printf "%s\\n" "$@"'
    values = ["me", "--output", "json", "two words", "$literal"]
    result = subprocess.run(prefix + values, capture_output=True, text=True, timeout=20)
    if "WSL_E_DISTRO_NOT_FOUND" in result.stderr + result.stdout:
        pytest.skip("Ubuntu WSL is not installed")
    assert result.returncode == 0
    assert result.stdout.splitlines() == values


@pytest.fixture
def camber(monkeypatch):
    spec = importlib.util.spec_from_file_location("camber_status", ADMIN / "camber_status.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setitem(sys.modules, "camber_status", module)
    monkeypatch.setattr(module, "cli_command", lambda: ["synthetic-camber"])
    return module


def test_successful_account_check_cannot_enable_compute_or_disclose_provider_data(
    camber, monkeypatch
):
    calls = []
    responses = [
        {"user_id": "private-id", "email": "private@example.test", "token": "secret-canary"},
        {"total": 3, "jobs": [{"cmd": "private-query", "token": "secret-canary"}]},
    ]

    def cli(args, **kwargs):
        calls.append(args)
        assert kwargs["timeout"] == 10 and kwargs["capture_output"] is True
        return SimpleNamespace(returncode=0, stdout=json.dumps(responses.pop(0)))

    monkeypatch.setattr(camber.subprocess, "run", cli)
    report = camber.inspect_account()
    assert report["authentication"] == "authenticated" and report["provider_job_total"] == 3
    assert report["job_submission_enabled"] is False and report["cutover"] == "blocked"
    assert report["remaining_gpu_hours"] is None
    assert calls == [
        ["synthetic-camber", "me", "--output", "json"],
        ["synthetic-camber", "job", "list", "--output", "json", "--size", "1"],
    ]
    assert not any(
        value in json.dumps(report)
        for value in ("secret-canary", "private-query", "private-id", "private@example.test")
    )


@pytest.mark.parametrize("failure", ["process", "timeout", "json", "identity"])
def test_failures_do_not_leak_output_or_continue_to_another_provider_operation(
    camber, monkeypatch, failure
):
    calls = []

    def cli(*args, **kwargs):
        calls.append(args)
        if failure == "timeout":
            raise subprocess.TimeoutExpired("synthetic-camber", 10, output="secret-canary")
        return SimpleNamespace(
            returncode=1 if failure == "process" else 0,
            stdout="secret-canary" if failure == "json" else "{}",
            stderr="secret-canary",
        )

    monkeypatch.setattr(camber.subprocess, "run", cli)
    report = camber.inspect_account()
    assert len(calls) == 1 and report["authentication"] == "unknown"
    assert report["job_submission_enabled"] is False
    assert "secret-canary" not in json.dumps(report)


@pytest.mark.parametrize("total", [True, -1, "0", None])
def test_untrusted_job_totals_are_not_reported_as_remaining_gpu_allowance(
    camber, monkeypatch, total
):
    responses = [{"user_id": "private"}, {"total": total}]
    monkeypatch.setattr(
        camber.subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=0, stdout=json.dumps(responses.pop(0))),
    )
    report = camber.inspect_account()
    assert report["provider_job_total"] is None and report["remaining_gpu_hours"] is None
    assert report["job_submission_enabled"] is False


def test_missing_cli_does_not_attempt_provider_access(camber, monkeypatch):
    monkeypatch.setattr(camber, "cli_command", lambda: None)
    monkeypatch.setattr(camber.subprocess, "run", lambda *a, **kw: pytest.fail("CLI ran"))
    assert camber.inspect_account()["authentication"] == "unknown"


@pytest.mark.parametrize(
    "authorized,action,status",
    [(False, "status", 403), (True, "start", 422), (True, "status", 200)],
)
def test_admin_nonce_is_required_and_only_status_can_reach_preflight(
    camber, monkeypatch, authorized, action, status
):
    monkeypatch.syspath_prepend(str(ADMIN))
    spec = importlib.util.spec_from_file_location("study_camber_admin_test", ADMIN / "server.py")
    server = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(server)
    calls = []
    monkeypatch.setattr(
        camber, "inspect_account", lambda: calls.append("read") or {"cutover": "blocked"}
    )
    handler = object.__new__(server.Handler)
    raw = json.dumps({"action": action}).encode()
    handler.path, handler.command = "/camber", "POST"
    handler.headers = {
        "Host": "127.0.0.1:8788",
        "Origin": server.ORIGIN,
        "Content-Length": str(len(raw)),
        "X-Local-Nonce": server.NONCE if authorized else "invalid",
    }
    handler.rfile = io.BytesIO(raw)
    sent = []
    handler.send = lambda value, code=200: sent.append((value, code))
    handler.handle_request()
    assert sent[0][1] == status
    assert calls == (["read"] if status == 200 else [])
