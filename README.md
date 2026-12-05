# CrewCommerce Studio

A human-in-the-loop e-commerce workbench that turns supplied product and market evidence into reviewable briefs with specialist AI agents.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)
![License](https://img.shields.io/badge/license-MIT-blue)

## What it does

- Runs five focused workflows for product launches, pricing, reviews, campaigns, and competitor briefs.
- Streams real CrewAI handoffs, with one targeted revision when a claim needs attention.
- Keeps recommendations advisory: no live-site scraping, price changes, or campaign publishing.

## Tech stack

| Technology | Role |
|---|---|
| **Python + FastAPI** | Serves the app and API, validates requests, and applies security limits. |
| **CrewAI + Flows** | Assigns specialist roles, manages handoffs, and controls the single revision pass. |
| **LiteLLM + Gemini** | Connects CrewAI to the configured LLM; API credentials remain server-side. |
| **HTML, CSS, JavaScript** | Builds the interface, workflow forms, live pipeline, and result display. |
| **Server-Sent Events (SSE)** | Streams actual agent lifecycle and text updates to the browser. |
| **Browser `localStorage`** | Keeps each visitor's last 10 runs in their own browser profile. |
| **Redis (production)** | Shares quotas and encrypted, content-free run metrics across app instances. |
| **GitHub Actions + email provider** | Runs the aggregate digest; the cron job is disrupted for now while delivery is restored. |

## Architecture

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

The browser stores full run history locally; the server keeps only aggregate telemetry. See the [internal architecture notes](docs/03-architecture.md) for request flow and trust boundaries.

## Screenshots

Real local-app screenshots. The sample form was filled in but not submitted; no LLM run was made for these captures. Click an image to view it full size.

| Overview | Workflow catalog |
|---|---|
| [![Live overview dashboard](docs/screenshots/01-overview.png)](docs/screenshots/01-overview.png) | [![Available workflows](docs/screenshots/02-workflows.png)](docs/screenshots/02-workflows.png) |

| Sample scenario | Browser-local history |
|---|---|
| [![Prefilled competitor brief](docs/screenshots/03-sample-scenario.png)](docs/screenshots/03-sample-scenario.png) | [![Private run history](docs/screenshots/04-run-history.png)](docs/screenshots/04-run-history.png) |

## Run locally

Requires Python 3.10+ and an LLM provider key for live runs.

```bash
git clone https://github.com/AvniBhardwaj1/crew-commerce-studio.git
cd crew-commerce-studio
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Add `LLM_API_KEY` to `.env`, then start the app:

```bash
uvicorn main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The interface works without a key, but live workflows require one and never return simulated output. Keep `.env` private.

## Privacy and safeguards

- Saved prompts and outputs stay in the visitor's browser; server-side metrics exclude run content. Live workflow input is sent to the configured LLM provider.
- Per-IP and global quotas, plus strict input and output limits, help protect the public demo.
- Every result is advisory and requires human review.
- Email delivery is paused while the disrupted cron job is restored.

## Tests

```bash
PYTHON_DOTENV_DISABLED=1 python -m unittest discover -s tests -v
```

## More details

The [study guide](docs/README.md) explains the agents. See the [API guide](docs/07-api-and-data.md) and [deployment/security guide](docs/11-security-and-deployment.md) for implementation and production setup.

Pull requests are welcome. Run the tests above and never include real secrets or visitor run data. Licensed under the [MIT License](LICENSE).
