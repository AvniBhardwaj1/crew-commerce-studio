# User interaction guide

## 1. Main screen

The desktop shell has a left navigation rail and a main content area. On narrow screens the navigation becomes a bottom bar.

| View | What it shows | Main interaction |
|---|---|---|
| Overview | Real workflow/agent counts, shared daily quota, this browser's recent runs, popular workflows, agent roster | Start a workflow |
| Workflows | All five workflow cards and their sequential steps | Open a prefilled workflow form |
| Agent team | Six human-readable agent profiles | Learn which specialist is intended for each task |
| Run history | This browser's locally stored runs and guardrail status | Review, export, or clear completed handoffs |
| About & Architecture | Builder, sequential design, security guardrails, and read-only digest preview | Inspect project decisions and digest configuration status |

The overview shows only real catalog values, server quota, and this browser's actual local history. It does not show sample KPIs or a fake trend chart.

## 2. Starting a workflow

1. Choose **Start a workflow** or a specific workflow card.
2. A native HTML dialog opens and selects the requested workflow.
3. The form changes to match the workflow:
   - Product launch: name, optional price, features/audience.
   - Pricing review: name, goal, current price, cost, market reference, context.
   - Review analysis: name and review text (one line per review).
   - Campaign planner: product/collection, campaign brief, channels.
   - Competitor brief: category and manually supplied observations.
4. The browser validates required fields. The server validates again.
5. Submit the request. The app opens a live orchestration view driven by actual backend SSE lifecycle and text events.
6. Select a started/completed agent node to inspect its streamed output and available latency/token telemetry.
7. On success, the app offers a result dialog with the full handoffs, telemetry, copy-as-Markdown, and download actions.
8. A successful run is saved in this browser's `localStorage` (up to 10 runs). The server stores only content-free aggregate metrics; no API exposes shared prompts or outputs.

The workflow dialog explicitly says it does not change prices, scrape pages, or publish campaigns.

## 3. Result dialog

The result dialog presents:

- workflow name and product/category,
- execution mode: CrewAI,
- ordered output cards,
- responsible agent label and stage title,
- measured latency, provider-reported token counts, optional configured cost estimate, guardrail status, and revision count,
- copy/download actions for a Markdown brief,
- human-review reminder.

Agent Markdown is sanitized on the server and rebuilt from an allowlisted tag set in the browser. User/model content never becomes an executable attribute or script. Close via the close control, the **Done** button, or the native dialog interaction.

## 4. Local history

Run history is origin-scoped browser storage. It survives refresh on the same browser profile but does not sync across devices and is not isolated between people sharing that same browser profile. **Clear history** removes the saved prompts and outputs from the browser. The server does not keep a shared copy.

## 5. About and digest preview

The About & Architecture view is linked below the Jules roster in the desktop sidebar and appears as an icon in collapsed/bottom navigation. It includes Avni Bhardwaj's owner card with GitHub only, sequential handoff principles, evidence boundaries, human review, and public-demo safeguards.

The read-only Email Digest Preview fetches `/api/digest/status`. It shows whether server-side email/cron configuration exists, the daily 08:30 IST schedule, and example digest contents. It does not show the recipient address and has no field or button to send mail. The only send path is the bearer-protected admin endpoint or scheduled GitHub Actions run.

## 6. Navigation and state

- Navigation buttons switch visible view sections without a page reload.
- Opening a workflow resets the form to that workflow's safe example values.
- Changing the workflow select re-renders the appropriate fields.
- The API catalog supplies workflow and agent lists at startup.
- Browser-local run history refreshes after a successful submission and when opening the history view.
- A network/API error appears in an accessible toast region.

## 7. Data fields and validation

Server-side constraints in `main.py`:

- `workflow`: one of five allowed IDs.
- `product_name`: 2–120 characters, nonblank after trimming.
- `context`: 8–3,000 characters, nonblank after trimming.
- `current_price`, `unit_cost`, `competitor_price`: optional positive numbers up to 1,000,000.
- `goal`: optional, max 300 characters.
- `channels`: optional list of up to four unique, supported channel names.
- Extra fields are forbidden; the whole HTTP request body is capped at 8 KiB.

Browser validation improves usability; server validation is the actual API boundary.

## 8. Responsive and accessibility behavior

- Sidebar collapses at tablet widths and becomes a bottom navigation on narrow screens.
- Cards reflow into fewer columns on mobile.
- Native `dialog` controls are used for workflow entry and results.
- The orchestration visualizer changes only when actual SSE events arrive; elapsed time measures wall-clock duration.
- Inputs have labels and maximum lengths.
- Keyboard focus is visible.
- Result updates use an `aria-live` region.
- `prefers-reduced-motion` minimizes animation.

## 9. Error/recovery scenarios

| Situation | User-facing behavior |
|---|---|
| Required value missing | Native form validation prevents submission |
| API says input invalid | API returns 422; client shows error toast |
| LLM key missing | API returns 503 with `LLM_API_KEY is not set`; no run is saved |
| Provider SDK/configuration missing | API returns 503 with configuration guidance |
| Provider/crew fails | Stream reports a generic `run_error`; no simulated output is substituted |
| Production quota/storage unavailable | API returns 503; no local production fallback is used |
| API unavailable at page load | Header says API unavailable and displays a toast |

