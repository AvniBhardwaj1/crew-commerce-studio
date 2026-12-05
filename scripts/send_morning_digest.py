from __future__ import annotations

import ipaddress
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


def _validated_url() -> str:
    value = os.getenv("SITE_URL", "").strip()
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("SITE_URL must be an HTTPS origin.")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment or parsed.port not in {None, 443}:
        raise ValueError("SITE_URL must not include a path, query, fragment, or non-HTTPS port.")
    hostname = parsed.hostname.lower()
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(
        (".localhost", ".local", ".internal", ".example")
    ):
        raise ValueError("SITE_URL must use the public deployment hostname.")
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        if ":" in hostname:
            raise ValueError("SITE_URL must use a public DNS hostname.")
    else:
        if not address.is_global:
            raise ValueError("SITE_URL must resolve to a public HTTPS host.")
    return f"https://{parsed.netloc}"


def main() -> int:
    try:
        url = _validated_url() + "/api/admin/send-digest"
        token = os.getenv("CRON_SECRET", "")
        if len(token) < 32:
            raise ValueError("CRON_SECRET must be configured with at least 32 characters.")
        request = urllib.request.Request(
            url,
            data=b"{}",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        opener = urllib.request.build_opener(NoRedirectHandler())
        with opener.open(request, timeout=20) as response:
            payload = json.loads(response.read(16_384))
        if not isinstance(payload, dict) or payload.get("status") != "sent":
            raise RuntimeError("The digest endpoint returned an unexpected response.")
        print(json.dumps({"status": payload["status"], "run_count": payload.get("run_count", 0)}))
        return 0
    except (OSError, ValueError, RuntimeError, urllib.error.URLError, json.JSONDecodeError) as exc:
        print(f"Morning digest request failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
