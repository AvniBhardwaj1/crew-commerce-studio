# Project overview

## At a glance

**CrewCommerce Studio** is a local-first learning prototype that demonstrates how a team of specialized AI agents can help with recurring e-commerce content and analysis work. A user selects a workflow, provides a product brief or observations, and receives a sequence of draft handoffs.

| Item | Description |
|---|---|
| Product type | Public single-page prototype / operations cockpit |
| Primary domain | E-commerce product and marketing operations |
| Runtime | FastAPI serves the browser app and JSON API |
| Default experience | Dashboard and catalog load; workflow runs require a configured LLM key |
| Workflow execution | CrewAI sequential crews with a configured LLM provider |
| Persistence | Browser-local run history (maximum 10 records); server aggregate telemetry only |

## The problem

An e-commerce operator repeatedly switches between research, copywriting, pricing checks, review triage, and campaign drafting. A single general-purpose assistant can lose focus across these different tasks, while a manual handoff between specialists takes time.

The project makes the “team” model tangible: each workflow has a small sequence of focused roles, an explicit task at each step, and an output that can be reviewed before use.

## Product intent

> Give a small commerce team a clear, reviewable first draft for repetitive work by assigning the work to focused specialists and preserving human approval.

This is a prototype for exploring multi-agent orchestration, not a claim that the agents independently operate a real store.

## Intended users

- **Store operator / founder:** creates product briefs and campaign drafts.
- **Commerce or marketing lead:** reviews and edits proposed copy and positioning.
- **Pricing or merchandising analyst:** compares supplied price inputs and checks margin assumptions.
- **Customer experience lead:** triages supplied review text and escalates concerning feedback.
- **Developer / evaluator:** studies how agents, tasks, tools, crews, and APIs fit together.

The interface presents itself as a public demo, not a connected business account.

## Product principles

1. **Specialize work:** use narrower agent roles rather than one persona for every task.
2. **Make handoffs visible:** show the workflow and the output from each step.
3. **Ground answers in supplied context:** no implied live research or invented store access.
4. **Keep a human in the loop:** generated content is a draft; no automatic publishing or repricing.
5. **Be honest about configuration:** a present key is not proof the provider is connected.
6. **Never fake a workflow:** missing credentials and provider failures are explicit errors, not simulated outputs.

## What “done” means for this prototype

- The user can see the available workflows and agent roster.
- A user with valid LLM configuration can submit a brief to each of five workflows and receive CrewAI handoffs.
- The pricing and review specialists can use narrowly scoped local tools during a real CrewAI run.
- Every completed run appears in browser-local history and survives refresh on the same browser profile.
- Agent lifecycle and streamed text are sent over SSE; the visualizer reflects only actual backend events.
- The server stores only content-free aggregate metrics for quotas and the protected digest.
- The app can be started with the documented commands and passes its focused tests.
- Tests mock the CrewAI execution boundary; actual provider execution needs credentials and separate verification.

## Explicitly not promised

- No live e-commerce catalog, order, inventory, CRM, or review-platform connection.
- No live competitor scraping or web search.
- No automatic changes to a storefront, campaign channel, or price.
- No multi-user accounts, access control, shared database, or production deployment guarantee.
- Full run history does not sync across devices and is not isolated between people sharing one browser profile.
