# Business requirements document (BRD)

## 1. Purpose

Define the business problem, target users, scope, and acceptance criteria for CrewCommerce Studio. This BRD describes the implemented learning prototype and separates it from possible future production capabilities.

## 2. Business problem and opportunity

Small e-commerce teams handle multiple recurring jobs that require different expertise: product listing copy, pricing analysis, review analysis, campaign planning, and competitor synthesis. Handling all of them manually creates repetitive work; using one broad assistant can obscure which expertise is needed and how a result was produced.

The prototype demonstrates a team-based alternative: assemble a small sequence of role-focused agents, provide task-specific context, and produce human-reviewable output.

## 3. Business objectives

| ID | Objective | How this prototype demonstrates it |
|---|---|---|
| BO-1 | Make specialist collaboration understandable | Workflow cards show the task sequence and agent catalog shows roles |
| BO-2 | Reduce blank-page effort for common commerce jobs | Five workflows return structured first drafts / analysis |
| BO-3 | Preserve human control | Results are advisory; no publishing or price changes exist |
| BO-4 | Make the product inspectable before configuration | UI and workflow catalog load without a key; workflow execution reports a clear configuration error |
| BO-5 | Make runs inspectable without exposing one visitor's data | Full results stay in browser-local history; server metrics are content-free and there are no history APIs |
| BO-6 | Make the public demo safer to operate | Per-IP/global quotas, request/token limits, protected digest, and production security headers |

There are no validated time-savings, conversion, revenue, or accuracy metrics. The dashboard avoids illustrative business KPIs and displays only live catalog, quota, benchmark, and browser-local run data.

## 4. Stakeholders

- **Primary:** store operator or founder initiating work.
- **Reviewing:** copy, marketing, pricing, or customer-experience specialist approving the draft.
- **Technical:** developer responsible for configuration, runtime, and future integrations.
- **Indirectly affected:** customers whose product reviews or customer-facing copy may be analyzed or drafted.

## 5. Scope

### In scope

- Overview dashboard, workflow catalog, agent roster, About & Architecture view, and browser-local run history.
- Product launch, pricing review, customer review analysis, campaign planning, and competitor brief.
- Field validation and structured API requests.
- CrewAI sequential orchestration for all five workflows, agent YAML configuration, and two narrow local tools.
- Clear key-configuration state and explicit missing-key/provider error reporting.
- Read-only morning digest preview and fixed-recipient Brevo/Resend/SMTP delivery.
- GitHub Actions scheduled/manual trigger and bearer-protected admin route.
- Production hardening for strict schemas, request caps, shared quotas, encrypted aggregate telemetry, exact-origin CORS, HTTPS, and security headers.
- Native CrewAI text streaming over SSE, Flow routing for a one-time targeted rewrite, telemetry, guardrail benchmark, and Markdown export.

### Out of scope for this version

- Direct Shopify, WooCommerce, Amazon, or other platform integrations.
- Live web research, competitor scraping, or scheduled monitoring.
- Automated email/social/ad publication.
- Automatically changing or deploying product prices.
- User login, passwords, roles, team collaboration, billing, and production observability.
- Data anonymization, deletion UI, or a formal compliance program.

## 6. Functional requirements

| ID | Requirement | Current implementation |
|---|---|---|
| FR-01 | Show workspace status and available workflows | Dashboard and workflow catalog; `/api/health`, `/api/workflows` |
| FR-02 | Let a user choose a workflow and enter task-specific context | Native dialog and conditional form templates in `static/app.js` |
| FR-03 | Validate required inputs and numeric constraints | Browser validation plus Pydantic validation in `main.py` |
| FR-04 | Run a product launch pipeline | Market framing → product copy → editorial check |
| FR-05 | Produce a pricing suggestion from supplied inputs | CrewAI pricing specialist can use a local margin calculator, then a human risk check |
| FR-06 | Analyze supplied review lines | CrewAI feedback specialist can use a local safety phrase scanner and summarize themes |
| FR-07 | Draft a channel-aware campaign direction | Campaign direction → channel concepts → claims review |
| FR-08 | Synthesize competitor notes by named brand, verification status, variant availability, and supplied product differentiators | Specific readout → grounded positioning angle → brand-specific evidence checks; no browsing |
| FR-09 | Show every handoff and execution mode | Result dialog shows title, agent, content, and CrewAI label |
| FR-10 | Preserve completed browser-local runs | `localStorage`, most recent 10 runs, with clear-history action |
| FR-11 | Return clear errors rather than simulated success | API returns a configuration error when `LLM_API_KEY` is absent and an execution error if CrewAI/provider work fails |
| FR-12 | Explain the owner, architecture, and guardrails | About & Architecture view below the sidebar crew list |
| FR-13 | Preview and send daily workflow insights safely | Read-only preview; scheduled/admin send targets only `DIGEST_RECIPIENT_EMAIL` |
| FR-14 | Bound public model usage and prevent shared-history disclosure | Atomic Redis quotas; no server run-history endpoints |

## 7. Non-functional requirements

- **Usability:** responsive interface; usable navigation and forms at desktop and mobile widths.
- **Accessibility:** semantic headings/regions, associated form labels, visible focus, native dialogs, reduced-motion support, live result area.
- **Reliability:** no-key and provider failures are explicit; no workflow response is fabricated.
- **Transparency:** the dashboard contains no fake business analytics; the visualizer follows actual SSE events.
- **Privacy:** full history is browser-local and survives refresh on the same browser profile; server-side metrics are allowlisted, content-free, encrypted in production Redis, and retained for 30 days. The configured LLM provider still receives submitted context.
- **Security boundary:** CrewAI agents have no browsing or code-execution capability. The public deployment requires the owner to configure secrets, Redis, exact host/origin, trusted proxy, provider billing caps, and email/GitHub settings.
- **Maintainability:** workflow definitions and prompts are centralized in `engine.py`; agent personas live in YAML.

## 8. Business rules

1. A recommendation is not an applied change.
2. Competitor analysis is limited to the notes supplied by the user.
3. Review keyword counts are heuristic indicators, not validated sentiment classification.
4. `LLM_API_KEY` is required; without it, workflow execution returns HTTP 503 and does not write history.
5. A configured `LLM_API_KEY` selects CrewAI mode. Provider/key validity is only proven when a run succeeds.
6. Browser history is local and capped at 10 entries; prompts and outputs are never written to server-side run storage.
7. Workflow limits are 3 per IP/hour, 15 global/hour, and 40 global/day, backed by Redis in production.

## 9. Assumptions and dependencies

- The operator has Python 3.10+ and can install the base requirements.
- A valid compatible LLM key and the CrewAI/LiteLLM dependencies are needed for actual workflow runs.
- The configured model string is accepted by the installed CrewAI release.
- The operator checks model output before using it with customers or changing a business decision.

## 10. Acceptance criteria

- A clean install can start the app and load the dashboard.
- Each of the five workflows is wired to a sequential CrewAI definition.
- Missing `LLM_API_KEY` returns HTTP 503 with the clear configuration error and no history entry.
- A configured workflow can be tested using a mocked CrewAI execution boundary without contacting a provider.
- Invalid/blank product data is rejected with HTTP 422.
- New runs appear in browser history and survive refresh; server metrics do not include prompts or outputs.
- SSE lifecycle events and the targeted rewrite path are covered with mocked CrewAI execution tests.
- The protected digest endpoint rejects missing/invalid bearer tokens and arbitrary recipient fields.
- Focused test suite covers schema, quotas, digest idempotency, and sanitized Markdown.

## 11. Success measures for a future pilot

Do not treat the sample dashboard as pilot evidence. A real pilot would first define a baseline, privacy controls, and a review process, then measure:

- time-to-first-draft per workflow,
- reviewer edit/rejection rate,
- unsupported-claim rate,
- usefulness rating by role,
- cost and latency per successful run,
- escalation recall for safety-related customer feedback.
