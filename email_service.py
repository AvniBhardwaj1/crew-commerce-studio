from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from typing import Any


class DigestConfigurationError(RuntimeError):
    pass


class DigestDeliveryError(RuntimeError):
    pass


class DigestAlreadySent(RuntimeError):
    pass


def _email_settings() -> dict[str, str]:
    provider = os.getenv("EMAIL_PROVIDER", "").strip().lower()
    recipient = os.getenv("DIGEST_RECIPIENT_EMAIL", "").strip()
    sender = os.getenv("EMAIL_FROM", "").strip()
    if provider not in {"brevo", "resend", "smtp"}:
        raise DigestConfigurationError("Email digest is not configured.")
    if not recipient or not sender:
        raise DigestConfigurationError("EMAIL_FROM and DIGEST_RECIPIENT_EMAIL are required.")
    if provider in {"brevo", "resend"} and not os.getenv("EMAIL_API_KEY", "").strip():
        raise DigestConfigurationError("EMAIL_API_KEY is required for the configured email provider.")
    if provider == "smtp":
        missing_smtp = [
            name for name, value in (
                ("SMTP_HOST", os.getenv("SMTP_HOST", "").strip()),
                ("SMTP_USERNAME", os.getenv("SMTP_USERNAME", "").strip()),
                ("SMTP_PASSWORD", os.getenv("SMTP_PASSWORD", "")),
            )
            if not value
        ]
        if missing_smtp:
            raise DigestConfigurationError(f"{', '.join(missing_smtp)} are required for SMTP email.")
    return {
        "provider": provider,
        "recipient": recipient,
        "sender": sender,
        "sender_name": os.getenv("EMAIL_FROM_NAME", "CrewCommerce Studio").strip(),
    }


def digest_email_configured() -> bool:
    try:
        _email_settings()
    except DigestConfigurationError:
        return False
    return True


def _send_rest(provider: str, api_key: str, payload: dict[str, Any]) -> None:
    import httpx

    url = "https://api.brevo.com/v3/smtp/email" if provider == "brevo" else "https://api.resend.com/emails"
    headers = {"api-key": api_key} if provider == "brevo" else {"Authorization": f"Bearer {api_key}"}
    try:
        with httpx.Client(timeout=httpx.Timeout(12.0, connect=4.0), follow_redirects=False) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise DigestDeliveryError("The configured email provider did not accept the digest.") from exc


def _send_smtp(settings: dict[str, str], subject: str, text_content: str, html_content: str) -> None:
    host = os.getenv("SMTP_HOST", "").strip()
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = formataddr((settings["sender_name"], settings["sender"]))
        message["To"] = settings["recipient"]
        message.set_content(text_content)
        message.add_alternative(html_content, subtype="html")

        if os.getenv("SMTP_USE_SSL", "").strip().lower() == "true":
            with smtplib.SMTP_SSL(host, port, timeout=12) as client:
                _smtp_authenticate(client)
                client.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=12) as client:
                client.ehlo()
                client.starttls()
                client.ehlo()
                _smtp_authenticate(client)
                client.send_message(message)
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        raise DigestDeliveryError("The configured SMTP server did not accept the digest.") from exc


def _smtp_authenticate(client: smtplib.SMTP) -> None:
    username = os.getenv("SMTP_USERNAME", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    if username:
        if not password:
            raise DigestConfigurationError("SMTP_PASSWORD is required when SMTP_USERNAME is set.")
        client.login(username, password)


def send_digest_email(subject: str, text_content: str, html_content: str) -> None:
    settings = _email_settings()
    if settings["provider"] == "smtp":
        _send_smtp(settings, subject, text_content, html_content)
        return

    if settings["provider"] == "brevo":
        payload = {
            "sender": {"name": settings["sender_name"], "email": settings["sender"]},
            "to": [{"email": settings["recipient"]}],
            "subject": subject,
            "textContent": text_content,
            "htmlContent": html_content,
        }
    else:
        payload = {
            "from": formataddr((settings["sender_name"], settings["sender"])),
            "to": [settings["recipient"]],
            "subject": subject,
            "text": text_content,
            "html": html_content,
        }
    api_key = os.getenv("EMAIL_API_KEY", "").strip()
    _send_rest(settings["provider"], api_key, payload)
