"""
Sends the password-reset email via Brevo's HTTP API.

This module is isolated and only ever called from one place (the
`/api/auth/forgot-password` endpoint). If Brevo isn't configured, or the
send fails for any reason, `send_password_reset_email` just returns False —
the endpoint's DB side (issuing/storing the reset token) already happened by
that point regardless, and the endpoint's response to the caller is the same
generic message either way, so a misconfigured/failed email never turns into
a confusing error or leaks whether an account exists.

Brevo (rather than a provider whose free/shared sending domain only
delivers to the account owner's own inbox) so this can actually reach any
user's real email once a single sender address is verified — see
BREVO_API_KEY / BREVO_FROM_EMAIL in .env.example for setup.
"""
import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


def is_configured() -> bool:
    return bool(settings.BREVO_API_KEY and settings.BREVO_FROM_EMAIL)


def send_password_reset_email(to_email: str, reset_url: str) -> bool:
    if not is_configured():
        logger.warning("Brevo not configured; skipping password reset email to %s", to_email)
        return False

    html = f"""
    <p>We received a request to reset the password for your PDF Intelligence account.</p>
    <p><a href="{reset_url}">Click here to choose a new password</a></p>
    <p>This link expires in {settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes.
    If you didn't request this, you can safely ignore this email — your password won't change.</p>
    """.strip()

    try:
        response = httpx.post(
            BREVO_API_URL,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "api-key": settings.BREVO_API_KEY,
            },
            json={
                "sender": {"email": settings.BREVO_FROM_EMAIL, "name": "PDF Intelligence"},
                "to": [{"email": to_email}],
                "subject": "Reset your PDF Intelligence password",
                "htmlContent": html,
            },
            timeout=10.0,
        )
        response.raise_for_status()
        return True
    except Exception:
        logger.exception("Failed to send password reset email to %s", to_email)
        return False
