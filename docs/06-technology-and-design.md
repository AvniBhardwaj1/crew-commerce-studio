# Technology stack and design

## 1. Technology stack

| Layer | Technology | Purpose |
|---|---|---|
| Web server / API | Python, FastAPI | Serves the UI and JSON endpoints |
| Request validation | Pydantic v2 | Enforces workflow IDs, lengths, and numeric bounds |
| Local server | Uvicorn | Runs the ASGI application |
| Browser structure | HTML5 | Semantic page regions and native dialogs |
| Browser styling | CSS | Responsive dashboard, cards, focus, reduced motion |
| Browser behavior | Vanilla JavaScript | Navigation, SSE parsing, event-driven visualizer, local history, export |
| Orchestration | CrewAI | Builds agents, tasks, streaming sequential crews, and conditional Flow routing |
| Model integration | LiteLLM and CrewAI's Google Gen AI extra | Provider-qualified model integration, including Gemini |
| Persona config | YAML / PyYAML | Stores live agent role, goal, and backstory |
| Local configuration | python-dotenv | Loads `.env` when the server starts |
| Browser history | `localStorage` | Up to 10 prompts/results per browser profile, survives refresh |
| Server metrics/quotas | Local JSON / TLS Redis + Fernet | Content-free telemetry, shared atomic rate limits, digest idempotency |
| Digest email | Brevo/Resend REST or standard-library SMTP | Fixed-recipient morning insights delivery |
| Markdown safety | markdown-it-py + nh3 + browser DOM allowlist | Render readable output without raw HTML/XSS |
| Tests | `unittest`, FastAPI `TestClient` | API, rate limits, digest safety, and workflow contracts |

There is no React/Vite/npm build for this standalone subproject. The FastAPI app serves files from `static/` directly.

## 2. Dependencies

All runtime dependencies, including CrewAI, LiteLLM support, PyYAML, Redis, cryptography, HTTPX, MarkdownIt, nh3, and python-dotenv, are installed from [`requirements.txt`](../requirements.txt). `LLM_API_KEY` and all email/storage/cron credentials are runtime secrets, not package dependencies, and must not be committed.

## 3. Design intent

The UI is an operations console for commerce work, rather than a generic chat screen:

- deep forest navigation rail establishes a calm workspace frame,
- warm neutral canvas and paper-like panels keep dense operational content readable,
- workflow sequences and agent roles are visible before running a task,
- green is used for status/actions and muted differentiated accents identify workflow families,
- restrained motion is limited to focus and state feedback,
- no remote images or font request is required for rendering.

The dashboard avoids invented business metrics. Catalog counts, quota, benchmark results, and browser-local activity are actual values. A live run uses a lightweight CSS/SVG orchestration visualizer whose states are driven by backend events; reduced-motion preferences disable most motion.

## 4. UI states

- **Ready:** key configuration status, available catalog, and prefilled form.
- **Submitting:** real SSE lifecycle events update the pipeline, activity feed, and selected agent output.
- **Completed:** result dialog with ordered handoffs, measured telemetry, guardrail status, and Markdown export.
- **Error:** generic event/toast with no success-shaped fallback.
- **Empty history:** instructs the user to start a workflow; no example history is displayed.
- **Stored history:** local to this browser profile with a clear-history action.
- **Digest preview:** read-only schedule/content status, with no email address or send action.
- **About & Architecture:** GitHub owner link, workflow principles, and implemented safeguards.

## 5. Browser compatibility notes

- Uses modern browser APIs such as `fetch`, `FormData`, `HTMLDialogElement.showModal`, and CSS `:has`.
- Native dialogs and `:has` are supported in current Chrome, Safari, and Firefox versions. Older browsers may need a polyfill or alternate checkbox styling.
- The rendered UI is self-contained and does not request remote image/font assets.
