# Setup, configuration, testing, and deployment

## 1. Local setup

Requirements: Python 3.10+ (3.11 recommended). From the project directory:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `LLM_API_KEY` and a compatible `LLM_MODEL` in `.env`, then run:

```bash
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000`. You can explore the UI without a key; workflow requests return the explicit missing-key error. The default model is Gemini 3.5 Flash Lite. The key is loaded at process startup; restart after changing it.

Completed runs are stored in this browser's `localStorage` (up to 10 records), not on the server. Use **Clear history** on shared devices. The server's git-ignored `data/run_metrics.json` contains allowlisted aggregate telemetry only; it does not contain prompts or generated content.

## 2. Production environment

Set the following as server-side environment variables in the host's secret manager:

```text
ENVIRONMENT=production
LLM_API_KEY=
LLM_MODEL=gemini/gemini-3.5-flash-lite
SITE_URL=https://your-real-host.example
ALLOWED_HOSTS=your-real-host.example
ALLOWED_ORIGINS=https://your-real-host.example
TRUST_PROXY_HEADERS=true
REDIS_URL=rediss://...
DATA_ENCRYPTION_KEY=
CRON_SECRET=
```

The `.example` host above is a placeholder, not a deployable domain. Production startup fails unless required values are real, exact, and internally consistent. Use a TLS Redis endpoint. Set `TRUST_PROXY_HEADERS=true` only when your platform edge overwrites both `X-Forwarded-For` and `X-Forwarded-Proto`; otherwise set up an equivalent trusted proxy before deployment.

Generate private values locally:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Production disables `/docs`, `/redoc`, and OpenAPI. It enforces HTTPS, exact hosts/origins, security headers, encrypted aggregate telemetry, and shared Redis quotas. Set a hard monthly model-provider spending limit before making the URL public. Check current free-tier terms for the LLM and Redis services; do not assume their quotas stay constant.

### Render + Upstash deployment

The repository includes a Render Blueprint in `render.yaml` for the Python web service. It pins Python 3.11, installs `requirements.txt`, binds Uvicorn to Render's `$PORT`, and uses `/api/health` for the health check. The Blueprint selects Render's Free plan; Render currently documents that free web services sleep after 15 minutes without traffic, take about a minute to wake, and have an ephemeral filesystem. The app stores production metrics in Redis, not local disk, but the cold start makes this suitable for a public portfolio demo rather than a latency-sensitive production service.

1. Create a TLS-enabled Redis database with a provider such as Upstash. Copy its `rediss://` connection URL.
2. In Render, create a new Blueprint from this repository's `main` branch and review `render.yaml`. The service's public URL is used for all three origin settings below.
3. Set the prompted `LLM_API_KEY` as a server-side secret. Never put it in this repository or the browser.
4. Set `SITE_URL` to the exact HTTPS origin Render assigns, `ALLOWED_HOSTS` to its hostname only, and `ALLOWED_ORIGINS` to that same HTTPS origin.
5. Set `REDIS_URL` to the TLS connection URL. Render generates `DATA_ENCRYPTION_KEY` and `CRON_SECRET` as Blueprint secrets.
6. Confirm from Render's current proxy documentation or a trusted deployment check that its edge overwrites both `X-Forwarded-For` and `X-Forwarded-Proto`; only then set `TRUST_PROXY_HEADERS=true`. Production startup deliberately fails until this and all required settings are valid.
7. Leave email variables and the scheduled digest unconfigured while email delivery is paused. Configure a verified sender and fixed recipient only when ready to resume it.
8. Deploy, then verify `https://<assigned-host>/api/health` returns `status: "ok"` and test a real run with a small prompt. A configured key alone does not prove provider connectivity.

Render's Free plan and the selected Redis/LLM free tiers have limits and may change. Check current provider terms and configure a hard Gemini spending limit before sharing the URL. See [Render's free-service limitations](https://render.com/docs/free) and [Upstash Redis setup](https://upstash.com/docs/redis/overall/getstarted).

## 3. Configure morning email

Select one provider:

**Brevo or Resend**

```text
EMAIL_PROVIDER=brevo
EMAIL_API_KEY=
EMAIL_FROM=
EMAIL_FROM_NAME=CrewCommerce Studio
DIGEST_RECIPIENT_EMAIL=
```

For Resend, use `EMAIL_PROVIDER=resend`. Email sender domains usually require provider-side verification.

**SMTP**

```text
EMAIL_PROVIDER=smtp
EMAIL_FROM=
EMAIL_FROM_NAME=CrewCommerce Studio
DIGEST_RECIPIENT_EMAIL=
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_USE_SSL=false
```

Port 587 uses STARTTLS. Use port 465 with `SMTP_USE_SSL=true` for implicit TLS. Production requires SMTP credentials.

The scheduled GitHub Actions workflow runs at `03:00 UTC` (08:30 IST) and supports `workflow_dispatch`. Add `SITE_URL` and the matching `CRON_SECRET` as GitHub repository secrets. Add the same cron secret and email settings to the server environment. The app always sends to the configured recipient; there is no public mail form. The status/preview UI displays neither the address nor credentials.

Provider free plans, sender requirements, and limits change. Verify current pricing in each provider dashboard. No email is sent during tests.

## 4. Tests and checks

```bash
PYTHON_DOTENV_DISABLED=1 python -m unittest discover -s tests -v
PYTHON_DOTENV_DISABLED=1 python -m compileall -q main.py engine.py orchestration.py guardrails.py settings.py storage.py security.py email_service.py digest.py markdown_utils.py scripts
node --check static/app.js
pip-audit
```

The test suite uses a temporary store and mocks CrewAI/email boundaries; it does not read `.env`, make LLM requests, or send messages. This project has no Node package manifest, so `npm audit` is not applicable.

## 5. Safe local smoke test

Avoid reading an existing local run history while previewing the UI:

```bash
PYTHON_DOTENV_DISABLED=1 METRICS_PATH=/tmp/crewcommerce-smoke-metrics.json uvicorn main:app --port 8012
```

1. Check `/api/health`, `/api/workflows`, and `/api/digest/status`.
2. Visit About & Architecture and verify the digest preview shows a status without an address.
3. Use a sample scenario with no key; confirm the explicit `LLM_API_KEY is not set` response.
4. With an intentionally configured model key, submit a real workflow and confirm the live pipeline follows backend SSE events; real provider use may incur cost.
5. Confirm the result appears in this browser's Run history and survives refresh; clear history and verify it is removed.
6. Test `POST /api/admin/send-digest` only after mail settings are configured; it sends aggregate metrics to the fixed recipient.
7. On production, verify HTTPS, headers, exact-origin behavior, quotas, browser-local history isolation, and scheduled/manual digest from the cloud environment.

Do not treat mocked tests or a configured key as proof of provider or email connectivity.

## 6. Troubleshooting

| Symptom | Likely cause / response |
|---|---|
| `LLM_API_KEY is not set` | Add it to the server environment and restart |
| Workflow returns 502 | Check server logs, provider key/model, network, and provider access |
| Production app fails at startup | Check the required production settings and TLS Redis connection |
| Workflow returns 429 | Per-IP/global hourly or daily cap was reached; honor `Retry-After` |
| Digest returns 401 | Compare the GitHub `CRON_SECRET` with the server secret |
| Digest returns 503 | Configure a supported email provider, sender, and fixed recipient |
| Digest returns 409 | It has already been sent for the current IST day |
| Email provider rejects message | Verify sender/domain and provider API credentials in its dashboard |

Never paste keys into source files, screenshots, issue trackers, or presentation materials. `.env` and common key/certificate formats are ignored by `.gitignore`; `.env.example` contains placeholders only.
