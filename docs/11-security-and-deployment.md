# Public demo security and deployment checklist

This checklist separates controls implemented in the repository from settings that only the owner can apply in hosting/provider dashboards. A successful local test does not prove a public deployment is configured.

## Implemented in code

- [x] Server-only credentials: `LLM_API_KEY`, email credentials, Redis URL, encryption key, and cron token are read by Python only.
- [x] Environment validation: production requires the model key, exact HTTPS host/origin, TLS Redis, valid Fernet key, trusted-proxy opt-in, and a 32+ character cron secret.
- [x] No debug mode, production API docs, or stack traces in API responses.
- [x] Workflow abuse limits: 3 runs/IP/hour, 15 runs/hour globally, and 40 runs/day globally. Production uses atomic Redis counters and fails closed if unavailable.
- [x] Cost/input bounds: 8 KiB request body, 3,000-character brief, 768 output tokens, 45-second model timeout, 2 agent iterations, and output character cap.
- [x] Strict Pydantic schema with extra fields forbidden, finite bounded numeric inputs, and validated unique channels.
- [x] Raw HTML disabled in Markdown, output sanitized server-side, and UI rebuilds only an allowlisted tag tree without attributes.
- [x] API errors are generic; no public server run-history endpoint exists.
- [x] Full prompts and outputs stay in the visitor's browser `localStorage`; server records contain only aggregate telemetry, are Fernet-encrypted before TLS Redis storage, and expire after 30 days.
- [x] Digest endpoint requires constant-time bearer-token comparison, accepts no recipient address, and is idempotent per IST day.
- [x] Exact-origin CORS/Origin checks, HTTPS redirect, HSTS, CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and restrictive Permissions Policy.
- [x] `.gitignore` blocks `.env`, common key/certificate formats, legacy local history, and local aggregate metrics. `.env.example` contains placeholders.
- [x] History review: five project-path commits and 85 non-`.env` text blobs were scanned for common high-confidence Google/OpenAI/GitHub/AWS token formats; no matches. `.env` content was deliberately excluded.

## Not applicable to this application

- **File uploads:** No upload endpoint or uploaded-file processing exists.
- **Passwords/login:** No password storage or login attempt flow exists.
- **Cookie security/CSRF tokens:** No cookies or cookie-authenticated state-changing route exists. State changes use exact-origin checks or bearer authentication.
- **SQL injection:** No SQL database or SQL query layer exists. Redis keys use fixed prefixes and generated/hashed identifiers.
- **Workspace ownership checks:** There is no account/workspace identity model. The API does not expose run history; the browser reads its own origin-scoped storage only.
- **`npm audit`:** No Node dependency manifest exists. The browser code uses platform APIs and has no frontend package install.

## Owner actions before public deployment

### Hosting/API dashboard

- [ ] Set `ENVIRONMENT=production` and set `LLM_API_KEY` and the provider-supported `LLM_MODEL` as server-side secrets.
- [ ] Create TLS Redis and set `REDIS_URL=rediss://...`; choose a free plan only after checking its current data, connection, and backup limits.
- [ ] Generate a new `DATA_ENCRYPTION_KEY` and `CRON_SECRET`; store them only in hosting secrets. Back up the encryption key securely—losing it makes stored records unreadable.
- [ ] Set `SITE_URL`, `ALLOWED_HOSTS`, and `ALLOWED_ORIGINS` to the real HTTPS deployment origin. The exact `SITE_URL` origin must be present in `ALLOWED_ORIGINS`.
- [ ] Confirm the hosting edge overwrites both forwarded headers before setting `TRUST_PROXY_HEADERS=true`; otherwise per-IP limiting may be inaccurate/spoofable.
- [ ] Confirm the hosting platform terminates HTTPS and supports the app's long-running CrewAI request within its execution timeout. Code sets a 45-second model timeout, but platform limits still apply.
- [ ] Set a hard monthly spending limit and alerts in the LLM provider dashboard before sharing the URL.
- [ ] Review provider data retention, model logging, and privacy terms before sending real customer content.
- [ ] Configure production log retention/access so tracebacks cannot be read by public visitors.

### Email and GitHub Actions

- [ ] Select Brevo, Resend, or SMTP; verify sender/domain and current free-tier sending limits in that provider's dashboard.
- [ ] Set server-side `EMAIL_PROVIDER`, `EMAIL_FROM`, `EMAIL_FROM_NAME`, `DIGEST_RECIPIENT_EMAIL`, and the appropriate API key or SMTP host/port/username/password.
- [ ] Add GitHub repository secrets `SITE_URL` and `CRON_SECRET`; ensure the cron secret exactly matches the server value.
- [ ] Enable Actions for the repository. `.github/workflows/morning-digest.yml` schedules `03:00 UTC` (08:30 IST); manual runs are available with `workflow_dispatch`.
- [ ] Confirm GitHub Actions' included usage and schedule behavior for the repository/plan.
- [ ] Run one manual digest only after verifying the configured fixed recipient; it sends real email and is locked for the current IST day.

### Repo and presentation

- [ ] Ensure the repository is private while configuring secrets; never commit `.env` or provider credentials.
- [ ] If an old `data/runs.json` or previous shared-run Redis namespace exists, assess and purge that legacy data separately; this version does not read or expose it.
- [ ] Rerun `pip-audit` against the installed requirements before release and review/update any new findings.
- [ ] Verify production headers, HTTPS, quotas, aggregate-only server storage, digest delivery, and browser-local history behavior in the actual deployment environment.

## Dependency audit record

`pip-audit` was run in an isolated Python 3.11 environment against the project requirements; it reported no known vulnerabilities after `cryptography` was upgraded to `50.0.2` (the requirement is constrained to `>=50,<51`). Rerun the audit before release. If it reports findings, review whether a compatible patch upgrade exists and rerun the tests. Do not ignore a finding solely because a dependency is transitive. This document does not claim that a real provider call, email, Redis deployment, or cloud security configuration has been exercised.
