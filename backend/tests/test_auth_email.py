"""Bounded transport tests; no live email or real credentials."""

import json
from unittest.mock import Mock
from urllib.error import URLError

import pytest

from app.core.settings import Settings
from app.services import auth_email


def test_runtime_https_payload_idempotency_and_redirect_rejection(monkeypatch):
    receipt = "00000000-0000-4000-8000-000000000001"
    response = Mock(status=200)
    response.read.return_value = json.dumps({"id": receipt}).encode()
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    opener = Mock()
    opener.open.return_value = response
    build = Mock(return_value=opener)
    monkeypatch.setattr(auth_email, "build_opener", build)
    settings = Settings(_env_file=None, resend_api_key="synthetic-secret")
    assert auth_email.send_code(settings, "fixture@example.com", "12345678", "event") == receipt
    request = opener.open.call_args.args[0]
    assert request.full_url == "https://api.resend.com/emails"
    assert request.get_header("Idempotency-key") == "cw-auth/event"
    assert opener.open.call_args.kwargs["timeout"] == 8
    payload = json.loads(request.data)
    assert "12345678" not in payload["subject"]
    assert payload["text"] and payload["html"]
    assert isinstance(build.call_args.args[0], auth_email.NoRedirect)
    assert (
        build.call_args.args[0].redirect_request(
            None, None, 302, None, None, "https://evil.example"
        )
        is None
    )


@pytest.mark.parametrize(
    "failure", [TimeoutError(), URLError("synthetic"), ValueError("invalid response")]
)
def test_timeout_or_failure_is_one_attempt_and_logs_no_sensitive_input(
    monkeypatch, caplog, failure
):
    opener = Mock()
    opener.open.side_effect = failure
    monkeypatch.setattr(auth_email, "build_opener", Mock(return_value=opener))
    settings = Settings(_env_file=None, resend_api_key="synthetic-private-key")
    assert auth_email.send_code(settings, "fixture@example.com", "12345678", "event") is None
    assert opener.open.call_count == 1
    assert "fixture@example.com" not in caplog.text
    assert "12345678" not in caplog.text
    assert "synthetic-private-key" not in caplog.text
