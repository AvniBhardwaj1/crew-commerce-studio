# Limitations, security status, and roadmap

## What this demo does not claim

### Product and model behavior

- The dashboard is not store analytics: it reports only catalog counts, quota, benchmark status, and browser-local run data.
- Competitor briefs use only submitted observations; agents do not browse or verify live pages.
- Review safety detection is a small keyword scanner, not validated NLP or a safety diagnosis.
- Pricing is advisory arithmetic, not elasticity, net profit, or a store price update.
- LLM output can be inaccurate or non-deterministic. Human review remains mandatory.
- Provider connectivity and digest delivery were not verified with real credentials as part of automated tests.

### Deployment prerequisites

Code includes shared atomic quotas, encrypted content-free aggregate metrics, exact-origin controls, HTTPS/security headers, protected digest delivery, and production startup validation. A public deployment still requires the owner to provision and configure:

- Hosting secrets for LLM, Redis TLS URL, Fernet key, cron token, and exact host/origin values.
- A reverse proxy that overwrites forwarded headers before enabling `TRUST_PROXY_HEADERS`.
- A Redis free tier with enough capacity and suitable retention/backups for aggregate telemetry. The app has no local fallback in production.
- An email provider account, verified sender/domain, fixed recipient, and matching GitHub Actions secrets.
- A hard monthly spend cap and alerting in the LLM provider dashboard.
- Provider-side log retention/privacy settings and service availability monitoring.

Free-tier limits and terms can change. Verify current provider dashboards; do not assume there are no usage limits or that a free plan is permanent.

## Security applicability

| Area | Status |
|---|---|
| Server-side LLM/email/cron credentials | Implemented; never sent to the frontend |
| `.env` and common secret-file ignores | Implemented in `.gitignore`; `.env.example` contains placeholders |
| Git-history scan | Five project-path commits/85 non-`.env` text blobs scanned for common high-confidence key formats; no matches. `.env` blobs were deliberately excluded. |
| Production debug/stack trace behavior | Debug false; docs disabled; generic error bodies, detailed traces only in server logs |
| Per-IP/global/hour/day workflow caps | Implemented through atomic Redis counters; production requires shared TLS Redis |
| Spend/token/input/time caps | Implemented: 3/IP/hour, 15 global/hour, 40 global/day, 3,000 context chars, 8 KiB request, 768 tokens, 45-second timeout |
| Schema/extra-field/body validation | Implemented with Pydantic and ASGI body limit |
| XSS prevention | Raw HTML disabled, server output sanitized, browser renders an element-only allowlist |
| Database query injection | No SQL or queryable database; Redis keys use fixed prefixes and generated/hashed identifiers |
| File upload restrictions | N/A: no file-upload feature or endpoint |
| Response minimization | Generic errors; production public run-history reads disabled; digest does not disclose recipient |
| Authentication/authorization | Bearer auth on admin digest; no user login/workspace records, so production history reads are disabled |
| Password hashing | N/A: no passwords or login storage |
| At-rest encryption | Fernet encryption for production aggregate metrics plus required Redis TLS; configure service-side access/encryption too |
| CORS/CSRF | Exact HTTPS origins and Origin checks; no cookie-authenticated requests, so cookie CSRF tokens are N/A |
| HTTPS/cookies/headers | HTTPS redirect, HSTS and standard security headers; no cookies exist, so cookie flags are N/A |
| Dependency audit | Run `pip-audit` after installing the locked/current requirements; no Node manifest, so `npm audit` is N/A |

## Sensible next steps

- Add a real evaluation set for groundedness, output-contract adherence, unsupported claims, pricing math, and review escalation.
- Consider encrypted export or client-side history retention controls if browser-local storage proves insufficient.
- Add provider cost/latency telemetry without recording secrets or raw customer context.
- Add authentication and owner-scoped records only if the product grows beyond a public recruiter demo.
- Require measured human-evaluation improvements before adding more agents or autonomous storefront actions.

## Non-goals

More agents alone are not a roadmap. This project intentionally does not scrape competitors, connect to a storefront, send user-entered mail, or let AI publish content or modify prices.
