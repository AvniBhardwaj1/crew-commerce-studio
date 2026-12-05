# API and data reference

## 1. Base URL and API docs

The browser uses same-origin URLs. Local development defaults to `http://127.0.0.1:8000`. Interactive `/docs`, `/redoc`, and OpenAPI endpoints exist only outside production.

## 2. Endpoints

### `GET /api/health`

Returns whether a non-empty `LLM_API_KEY` is configured. `mode: "crewai"` means a key is present; it is not a provider connectivity test.

### `GET /api/workflows`

Returns the five configured workflow descriptions, their ordered agent sequence, and six display-agent cards.

### `GET /api/dashboard`

Returns actual workflow and display-agent catalog counts, model-key presence, the server's remaining global daily run quota, and the result of the small local guardrail benchmark. It never includes visitor history or sample activity.

### `GET /api/digest/status`

Returns schedule, configuration booleans, and safe aggregate-only preview strings. It never returns the email address, provider key, or cron secret.

### `POST /api/runs/stream`

Validates the request, checks per-IP/global quotas, then streams CrewAI lifecycle events as Server-Sent Events. The request schema is the same as the non-streaming API example:

```json
{
  "workflow": "pricing",
  "product_name": "Everyday Yoga Mat",
  "context": "Protect gross margin while staying near the market reference.",
  "current_price": 48,
  "unit_cost": 18.5,
  "competitor_price": 44,
  "goal": "Protect margin",
  "channels": []
}
```

Events include `run_started`, `agent_started`, `agent_token`, `agent_completed`, optional `revision_requested` / `revision_started` / `revision_completed`, `rendering_final_brief`, and `run_complete`. Errors use `run_error`. The terminal `run_complete` event contains the run input, generated output, guardrail result, token/cost/latency telemetry, and a sanitized Markdown rendering for the browser. The browser stores completed records in its own local storage; the server does not save prompts or generated content.

The CrewAI Flow holds run content in memory while executing. Its persistence adapter snapshots only run ID and non-sensitive state flags, then removes the snapshot after completion.

### `POST /api/admin/send-digest`

Requires `Authorization: Bearer <CRON_SECRET>`. Its only accepted request body is empty or `{}`. Recipient addresses are rejected; delivery always uses `DIGEST_RECIPIENT_EMAIL`. A successful send returns status, aggregate run count, and date only. It is idempotent for each Asia/Kolkata calendar day.

### Public run-history endpoints

There are no server-side `GET /api/runs` or `GET /api/runs/{id}` endpoints. A visitor cannot retrieve another browser's prompts or outputs from the API.

## 3. Input schema and cost controls

`RunRequest` forbids unknown fields and enforces:

- a fixed workflow ID,
- product/category name: 2–120 characters,
- context: 8–3,000 characters,
- optional positive price/cost values, each at most 1,000,000 and finite,
- goal: at most 300 characters,
- at most four unique channels from Email, Instagram, TikTok, and Paid search.

Additional server limits:

- Request bodies: 8 KiB maximum, including chunked requests.
- Per IP: 3 workflow runs/hour.
- Global: 15 runs/hour and 40 runs/day.
- Per CrewAI output: 768 max tokens, 45-second timeout, at most 2 iterations per agent, and 16,000 characters maximum per task result.

Production quotas use atomic Redis counters and fail closed if Redis is unavailable. The IP is HMAC-digested before it is used in Redis keys; the raw IP is not stored.

## 4. Status/error mapping

| HTTP | Meaning |
|---|---|
| 200 | Health/catalog/dashboard/status or workflow stream started |
| 401 | Invalid or absent admin bearer token |
| 404 | Unknown route; server-side run-history routes are intentionally absent |
| 409 | Digest already sent for the current IST day |
| 413 | Request body exceeds 8 KiB |
| 422 | Input schema is invalid or extra fields were supplied |
| 429 | Workflow quota reached; retry delay is included |
| 500 | Unexpected internal error; response contains no stack trace |
| 502 | Digest delivery failed |
| 503 | Missing model configuration, unavailable quota/storage, or incomplete email configuration |

Once an SSE response starts, provider/workflow failures are sent as a generic `run_error` event; details remain in server logs.

## 5. Storage and privacy

### Browser history

- The browser stores up to 10 completed run records in `localStorage`, including the submitted prompt and generated output.
- History survives refresh on the same browser profile/device. It does not sync to another device or another visitor's browser.
- The Overview and Run history views include **Clear history**. Clear it before leaving a shared device; local storage is not an account or security boundary between people using the same browser profile.
- `localStorage` is origin-scoped and accessible to JavaScript running on this site; it is not encrypted or suitable for sensitive customer data.

### Server metrics

- Development stores only allowlisted, content-free telemetry in `data/run_metrics.json` (git-ignored).
- Production requires TLS Redis and a valid Fernet key. Aggregate records are encrypted before storage and expire after 30 days.
- Metrics contain generated run ID, workflow ID, timestamp, total/agent latency, token counts where reported, optional estimated cost, guardrail pass/review status, and revision count. They do not contain visitor IPs, prompts, product names, or agent output.
- The protected morning digest reads only these aggregate metrics.

### Other boundaries

- No SQL database/query layer exists.
- No login, password, cookie session, workspace ownership model, or user record access controls exist.
- No file upload surface exists.
- No cookies are used, so cookie-based CSRF tokens and cookie flags are not applicable. Exact-origin checks and bearer auth protect state-changing routes.
- Set a hard monthly spending limit in the LLM provider dashboard; the app's run quota is a separate guardrail, not a billing guarantee.
