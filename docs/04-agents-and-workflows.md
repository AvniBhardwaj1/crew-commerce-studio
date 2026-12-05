# Agents, tasks, tools, and workflows

## 1. Map to the CrewAI mental model

| CrewAI concept | Meaning here | Source |
|---|---|---|
| **Agent** | Specialist with a role, goal, and backstory | `config/agents.yaml` |
| **Task** | One ordered piece of work with an expected output | `engine.py` workflow prompts |
| **Tool** | A narrowly scoped capability an agent may call | `tools.py` |
| **Crew** | Ordered agents and tasks executed together | `_run_crewai()` in `engine.py` |
| **Process** | Collaboration pattern | `Process.sequential` |
| **Context** | Product brief, numeric inputs, channel choices, or supplied notes | Form → API payload → task prompt |

The six cards in the browser are a friendly display roster. The live CrewAI configuration has eight role keys: six specialist families plus editor and risk-review roles. A workflow uses only the roles it needs.

## 2. Display roster

| Display name | Focus shown in UI | Closest CrewAI role |
|---|---|---|
| Mira | Audience & positioning | Market research analyst |
| Eli | SEO & product storytelling | Product copywriter |
| Nia | Margin & market fit | Pricing analyst |
| Sam | Reviews & sentiment | Voice of Customer analyst |
| Ari | Channel planning | Campaign strategist |
| Jules | Evidence & brand safety | Editor / risk reviewer |

Workflow output names come from the live CrewAI roles configured for each workflow. The display roster is a UX summary, not a one-to-one database of runtime agent objects.

## 3. Live-mode persona design

Agent YAML uses the standard persona triangle:

- **Role:** what expertise the agent represents.
- **Goal:** what it should accomplish for this task.
- **Backstory:** the operating style, evidence boundaries, and quality bar.

Examples:

- The researcher must use supplied facts and label assumptions rather than imply live research.
- The copywriter must not invent specifications or guarantees.
- The pricing analyst must explain unit economics and keep suggestions advisory.
- The review analyst must distinguish evidence from interpretation and call out safety concerns.
- The competitor analyst must not imply browsing or monitoring.
- The editor flags claims requiring verification.

Runtime settings disable delegation, cap each agent at 2 iterations, cap each model completion at 768 tokens and 45 seconds, hide verbose reasoning, and do not add general tools.

## 4. Workflow catalog

### Product launch

1. **Market snapshot** — market researcher: infer audience/positioning from the supplied brief, with assumptions labeled.
2. **Product copy** — copywriter: draft title, description, and benefit-oriented bullets using supplied features.
3. **Editorial check** — editor: check unsupported claims and point out what to verify before publishing.

Context: product name and the user-provided features/audience text. A price can be supplied, but the copy prompt does not authorize creating an unprovided discount or financial claim.

### Pricing review

1. **Price recommendation** — pricing analyst: use current price, unit cost, optional competitor reference, and goal.
2. **Margin and risk check** — risk analyst: call out missing costs and assumptions; do not make a store update.

The local calculator tool, when called by the pricing specialist, compares the market target (average current and competitor price if both exist, otherwise current price) with a 30% gross-margin floor. The recommendation is rounded to cents. Gross margin excludes fulfillment, fees, tax, returns, and other costs. It is not net profit or an elasticity forecast.

### Review analysis

1. **Voice of customer** — feedback analyst: count supplied lines with a small keyword heuristic and identify common signals.
2. **Priority actions** — risk analyst: advise human follow-up; surface configured safety phrases for investigation.

The local safety scanner checks only a small configured keyword list. It is not validated sentiment analysis; a missed phrase is possible, and a safety flag is not a diagnosis. Theme analysis itself is performed by the configured LLM.

### Campaign planner

1. **Campaign direction** — strategist: convert the brief into an objective and message hierarchy.
2. **Channel concepts** — copywriter: create a short concept for each selected channel.
3. **Brand and claims review** — editor: check terms, dates, claims, and destination links before publishing.

The selected channels and brief are supplied context. The app does not post, schedule, or send content.

### Competitor brief

1. **Competitive readout** — competitor analyst: extract each named brand and its concrete observation, preserving source and uncertainty rather than repeating the whole brief.
2. **Positioning opportunity** — researcher: name the product's exact stated differentiators and connect them to competitor facts only where the evidence supports it.
3. **Evidence check** — risk analyst: list each named brand with the exact unverified claim or variant-specific availability note to check.

The live CrewAI agents synthesize the user's notes; there is no hardcoded competitor parser or mock analysis. The model is instructed to preserve evidence and uncertainty and to refer to supplied brand names and product differentiators. It does not browse, verify claims, or infer facts not present in the notes. Do not describe this as live competitor monitoring.

Example notes:

```text
Brand Y: An unverified Reddit leak claims its next earbuds have adaptive noise control.
Brand Z: Black variant is out of stock.
Our differentiators: wireless charging case; custom EQ app.
```

The output should name Brand Y and retain the leak's unverified status, scope Brand Z's stock note to the black variant, cite the charging case and EQ app by name, and turn those points into a specific positioning angle and verification checklist. It should not repeat the whole brief as the analysis.

## 5. Tools

Tools are available during CrewAI execution and only on the relevant specialist:

### Gross margin calculator

- Assigned to `pricing_analyst`.
- Uses a deterministic pure calculation helper during the real CrewAI workflow.
- Calculates a test price with the configured 30% gross-margin floor.
- Does not call a store API or apply a price.

### Review safety phrase scanner

- Assigned to `feedback_analyst`.
- Scans the supplied text for a small, explicit list of terms (for example: overheating, smoke, unsafe, hot).
- Returns text for human investigation when terms match.
- Is not a classifier, does not assess actual product safety, and cannot guarantee recall.

## 6. Why sequential?

The workflows have stable dependencies: research informs writing; writing informs review; analysis informs prioritization. A fixed sequence is easier to explain, test, and reproduce than a manager dynamically deciding which specialist to call.

Hierarchical delegation could be explored later for routing a mixed support request, but it is not implemented in this version.

## 7. Output contract

Each run returns an ordered list of output cards with role-specific contracts and word ceilings:

- `agent`: role/name responsible for the handoff,
- `title`: short stage name,
- `content`: original Markdown text retained server-side for digest formatting,
- `content_html`: sanitized Markdown with an allowlisted tag set for display.

The result also includes workflow identity, product/category, mode, status, timestamp, and run ID. All outputs should be reviewed before business use.

For Product Launch, the analyst owns the three-bullet market snapshot, brief assumptions, and missing inputs; the copywriter returns only title, short benefit-led copy, and scannable product bullets; Jules returns only specific claims to verify and high-impact edits. Other workflow stages have their own distinct contracts to avoid repeated assumptions, follow-up blocks, or verbatim draft handoffs.
