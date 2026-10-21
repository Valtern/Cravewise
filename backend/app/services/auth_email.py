"""Resend HTTPS transport; one bounded attempt, no redirects or automatic retries."""

import json
import logging
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

from app.core.settings import Settings

log = logging.getLogger(__name__)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def send_code(settings: Settings, email: str, code: str, challenge_id: str) -> str | None:
    minutes = settings.auth_code_minutes
    text = (
        f"Your CraveWise code is {code}. It expires in {minutes} minutes and works once. "
        "Enter it only in CraveWise. If you did not request this, ignore this email. "
        "Do not share this code. This mailbox does not accept replies."
    )
    payload = {
        "from": settings.auth_email_from,
        "to": [email],
        "subject": "Your CraveWise verification code",
        "text": text,
        "html": (
            '<div style="font:16px sans-serif;max-width:560px;margin:auto;padding:24px">'
            "<h1>Confirm your CraveWise request</h1>"
            f'<p style="font-size:32px;letter-spacing:4px"><strong>{code}</strong></p>'
            f"<p>Expires in {minutes} minutes. Use once, only in CraveWise.</p>"
            "<p>If you did not request this, ignore this email. Do not share the code.</p>"
            "<p>This mailbox does not accept replies.</p></div>"
        ),
    }
    request = Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {settings.resend_api_key.get_secret_value()}",
            "Content-Type": "application/json",
            "User-Agent": "CraveWise-auth/1",
            "Idempotency-Key": f"cw-auth/{challenge_id}",
        },
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            if response.status == 200:
                return str(UUID(json.loads(response.read(16384))["id"]))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, KeyError, TypeError):
        # Never log the request, response body, address, code or key.
        log.warning("Authentication email delivery failed; reservation retained")
    return None
