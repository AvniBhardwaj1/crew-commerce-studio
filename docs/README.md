# CrewCommerce Studio — study guide

Use these notes alongside the running app and source code. The documents explain both the product decisions and the implementation that exists today.

## Suggested reading path

1. [Project overview](./01-project-overview.md) — the problem, users, and product boundaries.
2. [Business requirements](./02-business-requirements.md) — BRD, functional scope, constraints, and acceptance criteria.
3. [Architecture](./03-architecture.md) — components, key configuration, and request lifecycle.
4. [Agents and workflows](./04-agents-and-workflows.md) — roles, tasks, contexts, tools, and sequential handoffs.
5. [Interaction guide](./05-interaction-guide.md) — what a user does in the UI and what the app does in response.
6. [Technology and design](./06-technology-and-design.md) — stack choices and the visual/interface approach.
7. [API and data](./07-api-and-data.md) — endpoints, validation, stored data, and error behavior.
8. [Setup and testing](./08-setup-and-testing.md) — run, configure, test, and troubleshoot the app.
9. [Presentation notes](./09-presentation-notes.md) — a live-demo script, talk track, and likely questions.
10. [Limitations and roadmap](./10-limitations-and-roadmap.md) — security applicability, deployment prerequisites, and responsible next steps.
11. [Public deployment security](./11-security-and-deployment.md) — controls, environment setup, cron, and cloud checklist.

## Source-of-truth files

- Product behavior and API: [`main.py`](../main.py)
- Workflow definitions and streaming CrewAI execution: [`engine.py`](../engine.py)
- Flow routing and non-sensitive persistence: [`orchestration.py`](../orchestration.py)
- Guardrail checks and benchmark: [`guardrails.py`](../guardrails.py)
- Production settings and validation: [`settings.py`](../settings.py)
- Content-free metrics storage and quotas: [`storage.py`](../storage.py)
- Request/security middleware: [`security.py`](../security.py)
- Email and digest service: [`email_service.py`](../email_service.py) and [`digest.py`](../digest.py)
- Safe Markdown rendering: [`markdown_utils.py`](../markdown_utils.py)
- Pure local tools and calculations: [`tools.py`](../tools.py)
- CrewAI personas and prompts: [`config/agents.yaml`](../config/agents.yaml)
- Browser interaction logic: [`static/app.js`](../static/app.js)
- Page structure and copy: [`static/index.html`](../static/index.html)
- Visual system and responsive rules: [`static/styles.css`](../static/styles.css)
- Automated API tests: [`tests/test_app.py`](../tests/test_app.py) and [`tests/test_engine.py`](../tests/test_engine.py)
- Quick start and dependency setup: [`README.md`](../README.md)

## Accuracy note

The interface and workflow catalog load without provider credentials in development, but production startup and workflow runs require `LLM_API_KEY`. There is no local or hardcoded workflow-output fallback. Tests mock CrewAI/email at the execution boundary and do not verify real provider connectivity or deployment configuration. Production additionally needs TLS Redis, host/origin/proxy settings, encryption/cron secrets, and provider dashboards. Full prompts/results are stored only in each browser's local history; the server keeps aggregate telemetry without visitor content. See the [security checklist](./11-security-and-deployment.md) before presenting deployment readiness.
