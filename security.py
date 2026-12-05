from __future__ import annotations

from typing import Any

from starlette.responses import JSONResponse, Response


class BodyLimitMiddleware:
    def __init__(self, app: Any, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "PATCH"}:
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                if int(content_length) > self.max_bytes:
                    response = JSONResponse({"detail": "Request body is too large."}, status_code=413)
                    await response(scope, receive, send)
                    return
            except ValueError:
                response = JSONResponse({"detail": "Invalid Content-Length header."}, status_code=400)
                await response(scope, receive, send)
                return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > self.max_bytes:
                response = JSONResponse({"detail": "Request body is too large."}, status_code=413)
                await response(scope, receive, send)
                return
            if not message.get("more_body", False):
                break

        delivered = False

        async def buffered_receive() -> dict[str, Any]:
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, buffered_receive, send)


class OriginCheckMiddleware:
    def __init__(self, app: Any, *, production: bool, allowed_origins: tuple[str, ...]) -> None:
        self.app = app
        self.production = production
        self.allowed_origins = frozenset(allowed_origins)

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] == "http" and self.production and scope["method"] in {"POST", "PUT", "PATCH", "DELETE"}:
            headers = dict(scope.get("headers", []))
            origin = headers.get(b"origin", b"").decode("latin-1").rstrip("/")
            if origin and origin not in self.allowed_origins:
                response = JSONResponse({"detail": "Origin is not allowed."}, status_code=403)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


class HTTPSOnlyMiddleware:
    def __init__(self, app: Any, *, production: bool, trust_proxy_headers: bool) -> None:
        self.app = app
        self.production = production
        self.trust_proxy_headers = trust_proxy_headers

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http" or not self.production:
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        forwarded_proto = headers.get(b"x-forwarded-proto", b"").split(b",", 1)[0].strip().lower()
        is_https = scope.get("scheme") == "https" or (
            self.trust_proxy_headers and forwarded_proto == b"https"
        )
        if is_https:
            await self.app(scope, receive, send)
            return

        host = headers.get(b"host", b"").decode("latin-1")
        path = scope.get("raw_path", scope.get("path", "/").encode("utf-8"))
        query = scope.get("query_string", b"")
        location = b"https://" + host.encode("latin-1") + path
        if query:
            location += b"?" + query
        response = Response(status_code=308, headers={"Location": location.decode("latin-1")})
        await response(scope, receive, send)


class SecurityHeadersMiddleware:
    def __init__(self, app: Any, *, production: bool) -> None:
        self.app = app
        self.production = production

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        async def send_with_headers(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend([
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                    (b"content-security-policy", (
                        b"default-src 'self'; base-uri 'self'; object-src 'none'; "
                        b"script-src 'self'; style-src 'self'; img-src 'self' data:; "
                        b"font-src 'self' data:; connect-src 'self'; form-action 'self'; "
                        b"frame-ancestors 'none'"
                    )),
                    (b"cross-origin-opener-policy", b"same-origin"),
                ])
                if self.production:
                    headers.append((b"strict-transport-security", b"max-age=31536000"))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)
