from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlsplit


def _csv(name: str) -> tuple[str, ...]:
    return tuple(value.strip() for value in os.getenv(name, "").split(",") if value.strip())


@dataclass(frozen=True)
class Settings:
    environment: str
    site_url: str
    allowed_hosts: tuple[str, ...]
    allowed_origins: tuple[str, ...]
    trust_proxy_headers: bool
    redis_url: str
    data_encryption_key: str
    cron_secret: str

    @property
    def production(self) -> bool:
        return self.environment == "production"

    @classmethod
    def from_env(cls) -> Settings:
        environment = os.getenv("ENVIRONMENT", "development").strip().lower()
        if environment not in {"development", "test", "production"}:
            raise RuntimeError("ENVIRONMENT must be development, test, or production.")
        return cls(
            environment=environment,
            site_url=os.getenv("SITE_URL", "").strip(),
            allowed_hosts=_csv("ALLOWED_HOSTS"),
            allowed_origins=tuple(value.rstrip("/") for value in _csv("ALLOWED_ORIGINS")),
            trust_proxy_headers=os.getenv("TRUST_PROXY_HEADERS", "").strip().lower() == "true",
            redis_url=os.getenv("REDIS_URL", "").strip(),
            data_encryption_key=os.getenv("DATA_ENCRYPTION_KEY", "").strip(),
            cron_secret=os.getenv("CRON_SECRET", ""),
        )

    def validate_production(self) -> None:
        if not self.production:
            return

        missing = [
            name for name, value in (
                ("LLM_API_KEY", os.getenv("LLM_API_KEY", "").strip()),
                ("CRON_SECRET", self.cron_secret),
                ("REDIS_URL", self.redis_url),
                ("DATA_ENCRYPTION_KEY", self.data_encryption_key),
                ("SITE_URL", self.site_url),
                ("ALLOWED_HOSTS", self.allowed_hosts),
                ("ALLOWED_ORIGINS", self.allowed_origins),
            )
            if not value
        ]
        if missing:
            raise RuntimeError(f"Missing production configuration: {', '.join(missing)}")
        if len(self.cron_secret) < 32:
            raise RuntimeError("CRON_SECRET must be at least 32 characters.")
        if not self.redis_url.startswith("rediss://"):
            raise RuntimeError("Production REDIS_URL must use TLS (rediss://).")
        if not self.trust_proxy_headers:
            raise RuntimeError(
                "Set TRUST_PROXY_HEADERS=true only when the hosting proxy overwrites "
                "X-Forwarded-For and X-Forwarded-Proto."
            )

        site = urlsplit(self.site_url)
        if (
            site.scheme != "https"
            or not site.hostname
            or site.path not in {"", "/"}
            or site.query
            or site.fragment
            or site.port not in {None, 443}
        ):
            raise RuntimeError("SITE_URL must be an HTTPS origin without a path.")
        if site.hostname not in self.allowed_hosts:
            raise RuntimeError("SITE_URL hostname must be included in ALLOWED_HOSTS.")
        if self.site_url.rstrip("/") not in self.allowed_origins:
            raise RuntimeError("ALLOWED_ORIGINS must include the SITE_URL origin.")
        if any(host.startswith(".") or "*" in host or "/" in host for host in self.allowed_hosts):
            raise RuntimeError("ALLOWED_HOSTS must contain exact hostnames.")
        for origin in self.allowed_origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.path not in {"", "/"}
                or parsed.query
                or parsed.fragment
                or parsed.username
                or parsed.password
                or parsed.port not in {None, 443}
            ):
                raise RuntimeError("ALLOWED_ORIGINS must contain exact HTTPS origins.")
            if parsed.hostname not in self.allowed_hosts:
                raise RuntimeError("Every ALLOWED_ORIGINS hostname must be in ALLOWED_HOSTS.")
        if "*" in self.allowed_origins or "*" in self.allowed_hosts:
            raise RuntimeError("Wildcard hosts and origins are not allowed in production.")

        provider = os.getenv("EMAIL_PROVIDER", "").strip().lower()
        if provider and provider not in {"brevo", "resend", "smtp"}:
            raise RuntimeError("EMAIL_PROVIDER must be brevo, resend, smtp, or empty.")
        if provider:
            required_email_values = {
                "EMAIL_FROM": os.getenv("EMAIL_FROM", "").strip(),
                "DIGEST_RECIPIENT_EMAIL": os.getenv("DIGEST_RECIPIENT_EMAIL", "").strip(),
            }
            if provider in {"brevo", "resend"}:
                required_email_values["EMAIL_API_KEY"] = os.getenv("EMAIL_API_KEY", "").strip()
            else:
                required_email_values["SMTP_HOST"] = os.getenv("SMTP_HOST", "").strip()
                required_email_values["SMTP_USERNAME"] = os.getenv("SMTP_USERNAME", "").strip()
                required_email_values["SMTP_PASSWORD"] = os.getenv("SMTP_PASSWORD", "")
            absent = [name for name, value in required_email_values.items() if not value]
            if absent:
                raise RuntimeError(f"Missing email configuration: {', '.join(absent)}")

        from cryptography.fernet import Fernet

        try:
            Fernet(self.data_encryption_key.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as exc:
            raise RuntimeError("DATA_ENCRYPTION_KEY must be a valid Fernet key.") from exc
