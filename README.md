# CrewCommerce Studio

CrewCommerce Studio is a human-in-the-loop e-commerce operations workbench where specialized CrewAI agents turn supplied product and market evidence into reviewable briefs.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)
![License](https://img.shields.io/badge/license-MIT-blue)

## Features

- **Multi-agent workflows:** product launches, pricing reviews, review analysis, campaign planning, and competitor briefs.
- **Live orchestration:** real CrewAI lifecycle and text events stream to the browser over Server-Sent Events.
- **Evidence-first review:** a CrewAI Flow can request one targeted copy revision; unsupported claims are flagged for a human.
- **Useful run telemetry:** per-agent latency, token usage, optional cost estimates, and guardrail results.
- **Privacy by design:** full run content is kept in the current browser's `localStorage`; the server retains only aggregate, content-free metrics.
- **Safe sharing:** markdown export, sample scenarios, and a fixed-recipient morning digest; visitors cannot trigger arbitrary emails.

Agents do not browse or verify live pages. Results are advisory: the application does not connect to a store, change prices, or publish campaigns.

## Demo walkthrough

These screenshots were captured from the running local app. The sample scenario is filled in but was not submitted; no LLM run was made during capture.

<details>
<summary>1. Overview dashboard — live counts, quota, and guardrail status</summary>
<br>
<img src="docs/screenshots/01-overview.png" alt="CrewCommerce Studio overview dashboard" width="100%">
</details>

<details>
<summary>2. Workflow catalog — specialist workflows and handoffs</summary>
<br>
<img src="docs/screenshots/02-workflows.png" alt="Catalog of the five CrewCommerce workflows" width="100%">
</details>

<details>
<summary>3. Sample scenario — competitor observations ready for review</summary>
<br>
<img src="docs/screenshots/03-sample-scenario.png" alt="Competitor brief form prefilled with the earbuds price-war sample" width="100%">
</details>

<details>
<summary>4. Run history — private, browser-local records</summary>
<br>
<img src="docs/screenshots/04-run-history.png" alt="Empty local run history with a clear-history control" width="100%">
</details>

<details>
<summary>5. About and architecture — workflow reasoning and guardrails</summary>
<br>
<img src="docs/screenshots/05-architecture.png" alt="About and architecture overview with safety controls" width="100%">
</details>

## Installation

Requirements: Python 3.10+ (Python 3.11 recommended), Node.js for the JavaScript syntax check, and a provider API key for live workflows.

```bash
git clone https://github.com/AvniBhardwaj1/crew-commerce-studio.git
cd crew-commerce-studio
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Add your provider key to `.env` as `LLM_API_KEY` and set `LLM_MODEL` to a provider-qualified model supported by CrewAI/LiteLLM. The example defaults to `gemini/gemini-3.5-flash-lite`. Never commit `.env` or paste secret values into issues.

## Usage

Start the local server:

```bash
uvicorn main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The interface and sample scenarios can be explored without a model key, but workflow execution requires a valid `LLM_API_KEY`; without one, the API reports a clear configuration error instead of returning simulated results.

Useful endpoints:

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Check application and model-key configuration |
| `GET` | `/api/workflows` | List workflow and agent catalog |
| `GET` | `/api/dashboard` | Read live catalog, quota, and benchmark status |
| `POST` | `/api/runs/stream` | Execute a validated workflow and stream events |
| `GET` | `/api/digest/status` | Read digest configuration status |
| `POST` | `/api/admin/send-digest` | Send the protected, fixed-recipient digest |

Interactive API documentation is disabled in production.

## Configuration

Copy `.env.example` to `.env`; keep all secrets server-side. Production additionally requires HTTPS hosting and TLS Redis for shared quota/metrics storage.

| Option | Default | Description |
|---|---|---|
| `LLM_API_KEY` | empty | Required provider API key for live workflow runs |
| `LLM_MODEL` | `gemini/gemini-3.5-flash-lite` | Provider-qualified model identifier |
| `LLM_BASE_URL` | empty | Optional provider-compatible API base URL |
| `ENVIRONMENT` | `development` | Use `production` to enable strict deployment requirements |
| `SITE_URL` | empty | Public application origin used by deployment integrations |
| `ALLOWED_HOSTS` | empty | Exact host allowlist; required in production |
| `ALLOWED_ORIGINS` | empty | Exact browser-origin allowlist; required in production |
| `REDIS_URL` | empty | TLS Redis URL for production quotas and aggregate telemetry |
| `DATA_ENCRYPTION_KEY` | empty | Fernet key for protected server-side telemetry |
| `CRON_SECRET` | empty | Bearer secret for the admin digest endpoint |
| `EMAIL_PROVIDER` | empty | Optional `brevo`, `resend`, or `smtp` delivery |
| `DIGEST_RECIPIENT_EMAIL` | empty | Server-configured digest recipient; never supplied by visitors |

See `.env.example` for SMTP and optional model-cost settings. Set provider billing limits before sharing a public instance.

## Privacy and safety

- Browser history stores up to 10 runs in that browser profile; it survives refresh on the same profile and can be cleared from the UI. It is not synced across devices and is not encrypted.
- Server metrics contain only an allowlisted set of aggregate fields, not prompts, product names, or generated text.
- Global and per-IP run quotas, request-size limits, output-token limits, schema validation, security headers, and protected admin routes are enforced server-side.
- The digest summarizes aggregate activity and sends only to `DIGEST_RECIPIENT_EMAIL`.

## Tests

```bash
PYTHON_DOTENV_DISABLED=1 python -m unittest discover -s tests -v
PYTHON_DOTENV_DISABLED=1 python -m compileall -q main.py engine.py orchestration.py guardrails.py settings.py storage.py security.py email_service.py digest.py markdown_utils.py scripts
node --check static/app.js
pip-audit
```

Tests use mocked provider/email boundaries and do not read `.env`, contact an LLM, or send email.

## Study guide

The [study guide](./docs/README.md) explains the business requirements, architecture, agents, workflows, UI interactions, API/data handling, security, deployment, and presentation narrative.

## Contributing

Pull requests are welcome. For substantial changes, open an issue first to discuss the approach. Run the tests above before submitting and never include real secrets or visitor run data.

## License

MIT. See [LICENSE](./LICENSE).
