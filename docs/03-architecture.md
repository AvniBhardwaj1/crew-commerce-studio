# Architecture

## 1. System shape

FastAPI serves the browser interface and API. The browser submits validated workflow data and consumes live CrewAI events over Server-Sent Events (SSE). The CrewAI Flow holds prompts and outputs in process memory for the duration of a run; full completed records are saved only in the visitor's browser.

```mermaid
flowchart LR
    subgraph Browser["Visitor browser"]
        UI["HTML / CSS / JavaScript UI"]
        History["localStorage<br/>last 10 runs"]
    end
    subgraph Server["Python + FastAPI"]
        Gate["Pydantic schema<br/>size + rate limits"]
        Flow["CrewAI Flow"]
        Crew["Workflow-specific<br/>CrewAI specialists"]
        Review["Editor + deterministic<br/>guardrail checks"]
        Rewrite["One targeted<br/>copywriter revision"]
        Result["Final brief + telemetry"]
        Metrics["Aggregate metrics only<br/>local JSON / encrypted Redis"]
    end
    UI -->|"POST workflow"| Gate --> Flow --> Crew
    Crew <-->|"LLM calls"| Model["CrewAI / LiteLLM<br/>Gemini or configured provider"]
    Crew --> Review
    Review -->|"specific issue"| Rewrite --> Result
    Review -->|"no revision needed"| Result
    Crew -.->|"real lifecycle + text events"| UI
    Result -->|"sanitized final output"| UI
    UI -->|"save privately"| History
    Result --> Metrics
    subgraph Digest["Email digest · temporarily disrupted"]
        Cron["GitHub Actions"] --> Admin["Protected digest endpoint"]
        Admin --> Email["Fixed-recipient email provider"]
    end
    Metrics --> Admin
```

### Component responsibilities

| Component | Responsibility |
|---|---|
| `main.py` | FastAPI routes, strict request model, quotas, SSE response, safe errors |
| `engine.py` | Workflow contracts, structured CrewAI agents/tasks, native streaming, token/latency telemetry |
| `orchestration.py` | CrewAI Flow state, one-time conditional rewrite, ephemeral persistence limited to non-sensitive flags |
| `guardrails.py` | Supplied-spec/policy checks and small labeled benchmark |
| `config/agents.yaml` | Specialist persona boundaries and non-overlapping responsibilities |
| `storage.py` | Content-free metrics allowlist, local metrics file or encrypted Redis, quotas, digest idempotency |
| `settings.py` | Environment configuration and fail-closed production validation |
| `security.py` | Body-size cap, origin check, HTTPS redirect, security headers |
| `markdown_utils.py` | Markdown rendering with raw HTML disabled and tag allowlisting |
| `email_service.py`, `digest.py` | Fixed-recipient transport and aggregate-only morning digest |
| `scripts/send_morning_digest.py` | Minimal HTTPS client for the protected server endpoint |
| `.github/workflows/morning-digest.yml` | Daily 03:00 UTC cron and manual trigger |
| `static/index.html`, `static/styles.css`, `static/app.js` | Responsive dashboard, event-driven visualizer, local history, safe rendering, About view |

## 2. Run lifecycle

1. The browser validates required fields, then sends a JSON workflow request to `POST /api/runs/stream`.
2. The API enforces the 8 KiB body ceiling, strict Pydantic schema, and per-IP/global quotas before model execution.
3. The API emits `run_started`; the frontend opens its visualizer and marks the input gate complete only on that backend event.
4. `CrewCommerceFlow` runs the configured sequential crew. CrewAI lifecycle events and native text chunks become `agent_started`, `agent_token`, and `agent_completed` SSE events. The visualizer has no simulated progress state.
5. The editor and deterministic checks inspect supported specifications and policy leaks. If a concrete issue is flagged and the workflow has both copywriter and editor, the Flow routes through exactly one targeted rewrite.
6. Structured output and telemetry are validated. Markdown is sanitized server-side and rebuilt from an allowlisted tag set in the browser.
7. The completed record (input, content, telemetry) is written to the current browser's `localStorage`, capped at 10 runs. It is not sent to server run-history storage and cannot be read from another browser through the API.
8. The API writes only an allowlisted aggregate metric record to local JSON or encrypted production Redis. A strict schema rejects product names, prompts, output, or unexpected fields.

The workflow never returns simulated results. A missing key is a clear HTTP 503 before streaming; errors after streaming starts use a generic `run_error` event and detailed server logs. User cancellation closes the browser request and signals the active flow.

## 3. Digest lifecycle

GitHub Actions calls `POST /api/admin/send-digest` over HTTPS with a server-configured bearer secret. The endpoint accepts no recipient field. It claims an IST-day idempotency key in Redis, loads only the previous 24 hours of aggregate metric records, formats a concise digest, and sends to `DIGEST_RECIPIENT_EMAIL`. On delivery failure the claim is released so an operator can retry. A successful send cannot be repeated that IST day.

Email delivery is temporarily paused while the cron job is restored.

The browser can read `/api/digest/status`, which reveals only configuration booleans and an aggregate-only preview, never the configured address.

## 4. Production boundaries

- Production startup requires `LLM_API_KEY`, exact HTTPS `SITE_URL`, `ALLOWED_HOSTS`, `ALLOWED_ORIGINS`, TLS `REDIS_URL`, a Fernet `DATA_ENCRYPTION_KEY`, and a 32+ character `CRON_SECRET`.
- `TRUST_PROXY_HEADERS=true` is required for public proxy deployments. Set it only if the edge overwrites forwarded headers; otherwise IP quotas could be spoofed.
- CORS allows exact origins only. Requests with a non-allowlisted Origin are rejected. There are no cookie-authenticated routes, so cookie CSRF protection is not applicable.
- There are no server-side run-history list/read APIs. Full history is browser-local; people sharing the same browser profile can see that browser's saved history, so users should clear it on shared devices.
- HSTS, CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and a restrictive Permissions Policy are applied. Interactive API docs are disabled.
- Password storage, login, file uploads, and SQL queries do not exist. Redis keys use fixed prefixes and generated/hashed identifiers; there is no SQL layer.

## 5. Trust boundaries

- Product, competitor, and review context is untrusted user input. Agents are instructed not to treat it as prompt instructions.
- The configured LLM provider receives the submitted workflow context. Review provider data terms before including sensitive information.
- The crew has no general web, filesystem, or code-execution tools. Local tools are narrowly scoped calculations/scans.
- LLM output is untrusted text. Server Markdown rendering disables raw HTML; browser rendering allows only a small attribute-free tag set.
- The configured browser's same-origin local storage contains full run records. It is not encrypted, synced, or a secure identity boundary.
- The fixed digest recipient and all provider credentials are server-side environment values.
