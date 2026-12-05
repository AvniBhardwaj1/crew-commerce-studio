const workflowIcons = {
  product_launch: ["✳", "symbol-violet"],
  pricing: ["⌁", "symbol-amber"],
  reviews: ["♡", "symbol-rose"],
  marketing: ["◉", "symbol-green"],
  competitors: ["⌖", "symbol-blue"],
};

const fieldTemplates = {
  product_launch: `
    <div class="field-grid">
      <div><label class="field-label" for="product-name">Product name</label><input id="product-name" name="product_name" required minlength="2" maxlength="120" value="CloudWalk Pro Running Shoes" data-testid="product-name"></div>
      <div><label class="field-label" for="product-price">Price (USD)</label><input id="product-price" name="current_price" type="number" min="0.01" step="0.01" value="129.99"></div>
    </div>
    <label class="field-label" for="product-context">Features and audience</label>
    <textarea id="product-context" name="context" required minlength="8" maxlength="3000" data-testid="workflow-context">CloudFoam cushioning, lightweight feel, reflective details. For recreational runners looking for everyday comfort and evening visibility.</textarea>
    <p class="field-hint">Only use claims you can verify against your product specs.</p>`,
  pricing: `
    <div class="field-grid">
      <div><label class="field-label" for="product-name">Product name</label><input id="product-name" name="product_name" required minlength="2" maxlength="120" value="Everyday Yoga Mat"></div>
      <div><label class="field-label" for="pricing-goal">Pricing goal</label><select id="pricing-goal" name="goal"><option>Protect margin</option><option>Match the market</option><option>Grow volume</option></select></div>
      <div><label class="field-label" for="current-price">Current price (USD)</label><input id="current-price" name="current_price" type="number" min="0.01" step="0.01" value="48.00"></div>
      <div><label class="field-label" for="unit-cost">Unit cost (USD)</label><input id="unit-cost" name="unit_cost" type="number" min="0.01" step="0.01" value="18.50"></div>
      <div><label class="field-label" for="competitor-price">Market reference (USD)</label><input id="competitor-price" name="competitor_price" type="number" min="0.01" step="0.01" value="44.00"></div>
    </div>
    <label class="field-label" for="workflow-context">Constraints and context</label>
    <textarea id="workflow-context" name="context" required minlength="8" maxlength="3000">Standard shipping is included. Please keep a comfortable margin and consider the market reference as directional only.</textarea>`,
  reviews: `
    <label class="field-label" for="product-name">Product name</label><input id="product-name" name="product_name" required minlength="2" maxlength="120" value="Studio Headphones">
    <label class="field-label" for="workflow-context">Customer reviews (one per line)</label>
    <textarea id="workflow-context" name="context" required minlength="8" maxlength="3000" data-testid="workflow-context">Great sound quality and comfortable for long calls.
The left ear stopped working after two weeks. Disappointed.
Easy to connect and the battery lasts a long time.
Charging case became hot and smelled unusual — please look into this.</textarea>
    <p class="field-hint">For safety-related feedback, the workflow flags text for human investigation.</p>`,
  marketing: `
    <label class="field-label" for="product-name">Product or collection</label><input id="product-name" name="product_name" required minlength="2" maxlength="120" value="CloudWalk Pro Running Shoes">
    <label class="field-label" for="workflow-context">Campaign brief</label>
    <textarea id="workflow-context" name="context" required minlength="8" maxlength="3000">Introduce the new lightweight daily trainer to recreational runners. Focus on comfort for everyday miles. No discount has been approved.</textarea>
    <span class="field-label">Channels</span>
    <div class="channel-options">${["Email", "Instagram", "TikTok", "Paid search"].map((item, index) => `<label class="channel-option"><input type="checkbox" name="channels" value="${item}" ${index < 2 ? "checked" : ""}>${item}</label>`).join("")}</div>`,
  competitors: `
    <label class="field-label" for="product-name">Product category</label><input id="product-name" name="product_name" required minlength="2" maxlength="120" value="Everyday running shoes">
    <label class="field-label" for="workflow-context">Your competitor observations</label>
    <textarea id="workflow-context" name="context" required minlength="8" maxlength="3000">Brand A: $139, reflective upper, currently in stock.
Brand B: $124 with free shipping, sale ends Friday (not independently verified).
Our product: $129, CloudFoam cushioning, evening visibility details.</textarea>
    <p class="field-hint">No sites are visited. Paste only information you are permitted to use.</p>`,
};

const HISTORY_KEY = "crewcommerce.browser-history.v1";
const MAX_LOCAL_RUNS = 10;
const state = {
  workflows: [],
  agents: [],
  currentWorkflow: "product_launch",
  llmConfigured: null,
  toastTimer: null,
  localRuns: [],
  activeRun: null,
  elapsedTimer: null,
  latestRecord: null,
};
const byId = (id) => document.getElementById(id);
const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[char]);

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status}).`);
  return body;
}

function initials(name) {
  return name.split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase();
}

function showToast(message, isError = false) {
  const region = byId("toast-region");
  const toast = document.createElement("div");
  toast.className = `toast${isError ? " is-error" : ""}`;
  toast.textContent = message;
  region.replaceChildren(toast);
  window.clearTimeout(state.toastTimer);
  state.toastTimer = window.setTimeout(() => toast.remove(), 4800);
}

function closePopovers(restoreFocus = false) {
  for (const [triggerId, panelId] of [
    ["workspace-switcher", "workspace-popover"],
    ["profile-menu", "profile-popover"],
  ]) {
    const trigger = byId(triggerId);
    const panel = byId(panelId);
    const wasOpen = !panel.hidden;
    panel.hidden = true;
    trigger.setAttribute("aria-expanded", "false");
    if (restoreFocus && wasOpen) trigger.focus();
  }
}

function togglePopover(triggerId, panelId) {
  const trigger = byId(triggerId);
  const panel = byId(panelId);
  if (!panel.hidden) {
    closePopovers();
    return;
  }
  closePopovers();
  panel.hidden = false;
  trigger.setAttribute("aria-expanded", "true");
}

function openInfoDialog(type) {
  const content = type === "configuration"
    ? {
      eyebrow: "MODEL CONFIGURATION",
      title: "Enable live workflow runs",
      description: "Set LLM_API_KEY in the server environment and restart the app. The key is never entered into or exposed by this browser.",
      points: [
        state.llmConfigured === true
          ? "The server reports a key is present; provider connectivity is confirmed only by a real run."
          : state.llmConfigured === false
            ? "No server-side key is detected, so live workflows are disabled."
            : "The app has not confirmed model configuration yet.",
        "No mocked or simulated workflow results are returned.",
        "The agents work from submitted facts and do not browse live sites.",
      ],
    }
    : {
      eyebrow: "PROJECT GUIDE",
      title: "How to use this demo",
      description: "Choose a workflow, try a sample scenario, and inspect the real agent handoffs before reviewing the final advisory brief.",
      points: [
        state.llmConfigured === true
          ? "CrewAI is configured; provider connectivity is confirmed only when a live run completes."
          : "Live runs are currently disabled until a server-side LLM key is available.",
        "Your saved runs stay in this browser profile and can be cleared from the session menu.",
        "Agents do not scrape websites, change prices, or publish campaigns.",
      ],
    };
  byId("info-dialog-eyebrow").textContent = content.eyebrow;
  byId("info-dialog-title").textContent = content.title;
  byId("info-dialog-description").textContent = content.description;
  const list = byId("info-dialog-list");
  list.replaceChildren(...content.points.map((point) => {
    const item = document.createElement("li");
    item.textContent = point;
    return item;
  }));
  const dialog = byId("info-dialog");
  if (dialog.open) dialog.close();
  dialog.showModal();
}

function readLocalRuns() {
  const saved = window.localStorage.getItem(HISTORY_KEY);
  if (!saved) return [];
  const parsed = JSON.parse(saved);
  if (!Array.isArray(parsed) || parsed.some((record) => !record || typeof record !== "object")) {
    throw new Error("Local run history has an invalid format. Clear it to start a new history.");
  }
  return parsed.slice(0, MAX_LOCAL_RUNS);
}

function loadLocalRuns() {
  try {
    state.localRuns = readLocalRuns();
  } catch (error) {
    state.localRuns = [];
    showToast(error.message, true);
  }
  renderLocalHistory();
}

function saveLocalRun(record) {
  const nextRuns = [record, ...state.localRuns.filter((item) => item.id !== record.id)]
    .slice(0, MAX_LOCAL_RUNS);
  try {
    window.localStorage.setItem(HISTORY_KEY, JSON.stringify(nextRuns));
    state.localRuns = nextRuns;
    renderLocalHistory();
    return true;
  } catch {
    showToast("The run completed, but this browser could not save local history.", true);
    return false;
  }
}

function setView(view) {
  closePopovers();
  const titles = {
    overview: "Overview",
    workflows: "Workflows",
    agents: "Agent team",
    activity: "Run history",
    about: "About & Architecture",
  };
  document.querySelectorAll(".view-section").forEach((section) => {
    const active = section.id === `view-${view}`;
    section.hidden = !active;
    section.classList.toggle("is-visible", active);
  });
  document.querySelectorAll("[data-view-target]").forEach((button) => {
    if (button.classList.contains("nav-item")) button.classList.toggle("is-active", button.dataset.viewTarget === view);
  });
  byId("current-location").textContent = titles[view] || "Overview";
  if (view === "activity") renderLocalHistory();
}

function clearLocalHistory() {
  try {
    window.localStorage.removeItem(HISTORY_KEY);
    state.localRuns = [];
    renderLocalHistory();
    closePopovers();
    showToast("This browser's run history has been cleared.");
  } catch {
    showToast("This browser could not clear its local history.", true);
  }
}

function renderAgents() {
  byId("mini-team").innerHTML = state.agents.map((agent) => `
    <div class="mini-agent"><span class="agent-avatar ${escapeHtml(agent.color)}">${escapeHtml(initials(agent.name))}</span><span>${escapeHtml(agent.name)}</span><small>${escapeHtml(agent.specialty.split(" ")[0])}</small></div>
  `).join("");
  byId("agent-strip").innerHTML = state.agents.map((agent) => `
    <article class="agent-mini-card">
      <span class="agent-avatar ${escapeHtml(agent.color)}">${escapeHtml(initials(agent.name))}</span>
      <span class="agent-mini-copy"><strong>${escapeHtml(agent.name)}</strong><small>${escapeHtml(agent.role)}</small></span>
    </article>
  `).join("");
  byId("agent-catalog").innerHTML = state.agents.map((agent) => `
    <article class="agent-profile-card">
      <div class="agent-profile-top"><span class="agent-avatar ${escapeHtml(agent.color)}">${escapeHtml(initials(agent.name))}</span><div><h3>${escapeHtml(agent.name)}</h3><p>${escapeHtml(agent.role)}</p></div></div>
      <span class="agent-specialty">${escapeHtml(agent.specialty)}</span>
    </article>
  `).join("");
}

function workflowIcon(id) {
  return workflowIcons[id] || ["✳", "symbol-violet"];
}

function renderWorkflows() {
  byId("workflow-catalog").innerHTML = state.workflows.map((workflow) => {
    const [icon, color] = workflowIcon(workflow.id);
    const shortAgents = workflow.agents.map((key) => ({
      market_researcher: "Research", copywriter: "Copy", editor: "Review", pricing_analyst: "Pricing",
      risk_analyst: "Risk", feedback_analyst: "Insights", marketing_strategist: "Strategy",
      competitor_analyst: "Market",
    }[key] || key));
    return `<article class="workflow-card" data-testid="workflow-card-${escapeHtml(workflow.id)}">
      <div class="workflow-card-top"><span class="workflow-icon ${color}">${icon}</span><button class="workflow-open" type="button" data-open-run="${escapeHtml(workflow.id)}" aria-label="Start ${escapeHtml(workflow.name)}">↗</button></div>
      <h3>${escapeHtml(workflow.name)}</h3><p>${escapeHtml(workflow.description)}</p>
      <div class="workflow-steps">${shortAgents.map((agent, index) => `${index ? '<span class="workflow-step-arrow">→</span>' : ""}<span class="workflow-step">${escapeHtml(agent)}</span>`).join("")}</div>
      <div class="workflow-card-bottom"><span class="workflow-human">${workflow.steps} sequential agent handoffs</span><button type="button" class="workflow-run" data-open-run="${escapeHtml(workflow.id)}">Start workflow →</button></div>
    </article>`;
  }).join("");
}

function formatTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  });
}

function renderHistory(records) {
  const list = byId("history-table");
  byId("history-count").textContent = `${records.length} ${records.length === 1 ? "run" : "runs"}`;
  if (!records.length) {
    list.innerHTML = '<div class="history-empty">No workflows in this browser yet. Start one to create your first handoff.</div>';
    return;
  }
  list.innerHTML = `<table class="history-table">
    <thead><tr><th>WORKFLOW</th><th>PRODUCT / CATEGORY</th><th>STATUS</th><th class="hide-mobile">GUARDRAIL</th><th class="hide-mobile">COMPLETED</th><th><span class="visually-hidden">Actions</span></th></tr></thead>
    <tbody>${records.map((record) => {
      const [icon, color] = workflowIcon(record.workflow_id);
      const guardrailStatus = record.telemetry?.guardrail_check?.status || "—";
      return `<tr>
        <td><span class="history-workflow"><span class="history-symbol ${color}">${icon}</span>${escapeHtml(record.workflow)}</span></td>
        <td>${escapeHtml(record.product_name)}</td>
        <td><span class="status-chip">${escapeHtml(record.status)}</span></td>
        <td class="hide-mobile"><span class="guardrail-chip ${guardrailStatus === "pass" ? "is-pass" : "is-review"}">${escapeHtml(guardrailStatus)}</span></td>
        <td class="hide-mobile">${escapeHtml(formatTime(record.created_at))}</td>
        <td><button class="history-open" type="button" data-view-run="${escapeHtml(record.id)}" data-testid="history-open-${escapeHtml(record.id)}">Open</button></td>
      </tr>`;
    }).join("")}</tbody>
  </table>`;
}

function renderRecentRuns() {
  const list = byId("recent-runs-list");
  const latest = state.localRuns.slice(0, 3);
  if (!latest.length) {
    list.innerHTML = '<p class="recent-empty">No live runs from this browser yet. Start with a workflow or a sample scenario.</p>';
    return;
  }
  list.innerHTML = latest.map((record) => {
    const telemetry = record.telemetry || {};
    const latency = Number.isFinite(telemetry.total_latency_ms)
      ? `${Math.round(telemetry.total_latency_ms).toLocaleString()} ms`
      : "Latency unavailable";
    return `<button type="button" class="recent-run-item" data-view-run="${escapeHtml(record.id)}">
      <span><strong>${escapeHtml(record.workflow)}</strong><small>${escapeHtml(record.product_name)}</small></span>
      <span class="recent-run-meta">${escapeHtml(latency)} <i aria-hidden="true">·</i> ${escapeHtml(telemetry.guardrail_check?.status || "—")}</span>
    </button>`;
  }).join("");
}

function renderLocalHistory() {
  renderHistory(state.localRuns);
  renderRecentRuns();
  byId("session-run-count").textContent = String(state.localRuns.length);
  byId("workspace-run-count").textContent = `${state.localRuns.length} saved ${state.localRuns.length === 1 ? "run" : "runs"} here`;
  byId("profile-run-count").textContent = `${state.localRuns.length} saved ${state.localRuns.length === 1 ? "run" : "runs"} in this browser`;
  const latest = state.localRuns[0];
  if (!latest) {
    byId("dashboard-last-run").textContent = "No runs in this browser";
    byId("dashboard-guardrail-status").textContent = "Not run yet";
  } else {
    const latency = latest.telemetry?.total_latency_ms;
    byId("dashboard-last-run").textContent = Number.isFinite(latency)
      ? `${Math.round(latency).toLocaleString()} ms`
      : "Completed";
    byId("dashboard-guardrail-status").textContent = latest.telemetry?.guardrail_check?.status === "pass"
      ? "Passed"
      : "Review recommended";
  }
}

async function loadDashboard() {
  try {
    const [health, dashboard, catalog] = await Promise.all([
      api("/api/health"), api("/api/dashboard"), api("/api/workflows"),
    ]);
    state.workflows = catalog.workflows;
    state.agents = catalog.agents;
    state.llmConfigured = health.crew_enabled === true;
    byId("workspace-date").textContent = new Date().toLocaleDateString(undefined, {
      weekday: "long", month: "long", day: "numeric", year: "numeric",
    }).toUpperCase();
    byId("week-number").textContent = "LIVE DEMO";
    byId("health-label").textContent = state.llmConfigured ? "CrewAI configured" : "LLM key required";
    byId("configuration-title").textContent = state.llmConfigured
      ? "CrewAI is configured."
      : "Workflow runs need an LLM key.";
    byId("configuration-detail").textContent = state.llmConfigured
      ? "A server-side LLM key is present. Provider connectivity is confirmed only when a live workflow runs."
      : "Add LLM_API_KEY to the server environment and restart the app. No simulated workflow output is available.";
    byId("sidebar-mode").textContent = state.llmConfigured ? "CrewAI configured" : "LLM key required";
    byId("sidebar-mode-note").textContent = state.llmConfigured
      ? "Provider checked on first run"
      : "Workflow runs are disabled";
    byId("dashboard-model-status").textContent = state.llmConfigured
      ? "Key configured · run to verify"
      : "Configuration required";
    document.querySelector(".system-status").classList.toggle("is-demo", !state.llmConfigured);
    byId("workflow-count").textContent = String(dashboard.workflow_count);
    byId("agent-count").textContent = String(dashboard.agent_count);
    byId("daily-quota-remaining").textContent = String(dashboard.daily_quota.remaining);
    byId("daily-quota-caption").textContent = `${dashboard.daily_quota.limit} shared runs per day maximum`;
    byId("workflow-nav-count").textContent = String(dashboard.workflow_count).padStart(2, "0");
    byId("all-workflows-count").textContent = `${dashboard.workflow_count} workflows`;
    const benchmark = dashboard.guardrail_benchmark;
    byId("benchmark-status").textContent = `${benchmark.passed}/${benchmark.total} checks ${benchmark.status === "pass" ? "passed" : "need review"}`;
    renderAgents();
    renderWorkflows();
    renderLocalHistory();
    await loadDigestStatus();
  } catch (error) {
    byId("health-label").textContent = "API unavailable";
    byId("dashboard-model-status").textContent = "API unavailable";
    document.querySelector(".system-status").classList.add("is-demo");
    showToast(`Could not connect to the app API: ${error.message}`, true);
  }
}

function openRunDialog(workflow = "product_launch") {
  state.currentWorkflow = workflow;
  byId("workflow-select").innerHTML = state.workflows.map((item) =>
    `<option value="${escapeHtml(item.id)}">${escapeHtml(item.name)}</option>`
  ).join("");
  byId("workflow-select").value = workflow;
  renderFormFields(workflow);
  byId("run-dialog").showModal();
}

function renderFormFields(workflow) {
  byId("form-fields").innerHTML = fieldTemplates[workflow] || fieldTemplates.product_launch;
  state.currentWorkflow = workflow;
}

function getFormPayload(form) {
  const values = new FormData(form);
  const numeric = (name) => {
    const value = values.get(name);
    return value === null || value === "" ? null : Number(value);
  };
  return {
    workflow: state.currentWorkflow,
    product_name: String(values.get("product_name") || "").trim(),
    context: String(values.get("context") || "").trim(),
    current_price: numeric("current_price"),
    unit_cost: numeric("unit_cost"),
    competitor_price: numeric("competitor_price"),
    goal: values.get("goal") ? String(values.get("goal")) : null,
    channels: values.getAll("channels").map(String),
  };
}

function applyScenario(scenario) {
  const scenarios = {
    earbuds: {
      workflow: "competitors",
      product: "Wireless earbuds",
      context: "Brand Y: an unverified Reddit leak claims 52-hour battery life. Brand Z: black variant is currently out of stock. Our product differentiators: wireless charging case and custom EQ app.",
    },
    chair: {
      workflow: "product_launch",
      product: "Ergonomic chair",
      context: "Sparse verified input: adjustable seat height and mesh back.",
    },
    saas: {
      workflow: "marketing",
      product: "SaaS security platform",
      context: "Vendor A's blog says it is SOC 2 compliant, but the claim is unverified. Our listed features include two-factor authentication and audit logs; no independent compliance attestation was supplied. Do not promise certification.",
    },
  }[scenario];
  if (!scenarios) return;
  byId("workflow-select").value = scenarios.workflow;
  renderFormFields(scenarios.workflow);
  const product = document.querySelector('[name="product_name"]');
  const context = document.querySelector('[name="context"]');
  if (product) product.value = scenarios.product;
  if (context) context.value = scenarios.context;
}

function showResults(record) {
  state.latestRecord = record;
  const meta = byId("result-meta");
  meta.replaceChildren();
  [record.workflow, record.product_name, "Live CrewAI run"].forEach((label) => {
    const chip = document.createElement("span");
    chip.textContent = label;
    meta.append(chip);
  });
  renderTelemetry(record.telemetry);
  const list = byId("result-output-list");
  list.replaceChildren();
  record.outputs.forEach((output) => {
    const card = document.createElement("article");
    card.className = "output-card";
    card.dataset.agentId = output.agent_id || "";
    const title = document.createElement("h3");
    title.textContent = output.title;
    const agent = document.createElement("p");
    agent.className = "output-agent";
    agent.textContent = output.agent;
    const content = document.createElement("div");
    content.className = "output-content formatted-markdown";
    appendSafeMarkdown(content, output.content_html || escapeHtml(output.content));
    card.append(title, agent, content);
    list.append(card);
  });
  byId("result-kicker").textContent = "CREWAI · SEQUENTIAL HANDOFF";
  byId("result-title").textContent = `${record.workflow} complete`;
  byId("result-dialog").showModal();
}

function renderTelemetry(telemetry = {}) {
  const panel = byId("run-telemetry");
  panel.replaceChildren();
  const usage = telemetry.token_usage || {};
  const guardrail = telemetry.guardrail_check || {};
  const cost = Number.isFinite(telemetry.estimated_cost_usd)
    ? `$${telemetry.estimated_cost_usd.toFixed(6)}`
    : "Not configured";
  const totalTokens = Number.isFinite(usage.total_tokens)
    ? usage.total_tokens.toLocaleString()
    : "Unavailable";
  const facts = [
    ["Run latency", Number.isFinite(telemetry.total_latency_ms) ? `${Math.round(telemetry.total_latency_ms).toLocaleString()} ms` : "Unavailable"],
    ["Tokens", totalTokens],
    ["Estimated cost", cost],
    ["Guardrail check", guardrail.status === "pass" ? "Passed" : "Review recommended"],
    ["Revision passes", String(telemetry.revision_passes ?? 0)],
  ];
  facts.forEach(([label, value]) => {
    const item = document.createElement("div");
    item.className = "telemetry-item";
    const heading = document.createElement("span");
    heading.textContent = label;
    const detail = document.createElement("strong");
    detail.textContent = value;
    item.append(heading, detail);
    panel.append(item);
  });
  const agents = Array.isArray(telemetry.agents) ? telemetry.agents : [];
  agents.forEach((agent) => {
    if (typeof agent.agent_id !== "string") return;
    const detail = document.createElement("p");
    detail.className = "agent-telemetry";
    const tokens = Number.isFinite(agent.input_tokens) && Number.isFinite(agent.output_tokens)
      ? `${agent.input_tokens + agent.output_tokens} tokens`
      : "tokens unavailable";
    detail.textContent = `${agent.name || agent.agent_id}: ${Number.isFinite(agent.latency_ms) ? `${Math.round(agent.latency_ms)} ms` : "latency unavailable"} · ${tokens}`;
    panel.append(detail);
  });
  if (Array.isArray(guardrail.issues) && guardrail.issues.length) {
    const review = document.createElement("ul");
    review.className = "guardrail-issues";
    guardrail.issues.forEach((issue) => {
      const line = document.createElement("li");
      line.textContent = issue;
      review.append(line);
    });
    panel.append(review);
  }
}

function appendSafeMarkdown(target, markup) {
  const allowedTags = new Set(["p", "br", "h1", "h2", "h3", "h4", "strong", "em", "ul", "ol", "li", "blockquote", "code", "pre", "hr"]);
  const blockedTags = new Set(["script", "style", "iframe", "object", "embed", "svg", "math"]);
  const parsed = new DOMParser().parseFromString(String(markup), "text/html");
  function appendNode(parent, node) {
    if (node.nodeType === Node.TEXT_NODE) {
      parent.append(document.createTextNode(node.textContent || ""));
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    const tag = node.tagName.toLowerCase();
    if (blockedTags.has(tag)) return;
    if (!allowedTags.has(tag)) {
      node.childNodes.forEach((child) => appendNode(parent, child));
      return;
    }
    const element = document.createElement(tag);
    node.childNodes.forEach((child) => appendNode(element, child));
    parent.append(element);
  }
  parsed.body.childNodes.forEach((node) => appendNode(target, node));
}

async function loadDigestStatus() {
  const badge = byId("digest-status-badge");
  try {
    const digest = await api("/api/digest/status");
    badge.textContent = digest.enabled ? "Scheduled" : "Temporarily paused";
    badge.classList.toggle("is-ready", digest.enabled);
    byId("digest-schedule").textContent = digest.enabled
      ? digest.schedule
      : "Morning email delivery is paused while the cron job is restored.";
    const list = byId("digest-preview-list");
    list.replaceChildren();
    digest.preview.forEach((item) => {
      const line = document.createElement("li");
      line.textContent = item;
      list.append(line);
    });
    byId("digest-note").textContent = digest.enabled
      ? "The recipient is configured privately on the server; the address is not shown here."
      : "We're working to restore the schedule. This preview never sends email.";
  } catch {
    badge.textContent = "Status unavailable";
    badge.classList.remove("is-ready");
  }
}

function appendFeed(message, kind = "event", timestamp = new Date().toISOString()) {
  const list = byId("live-feed");
  const item = document.createElement("li");
  item.className = `feed-item feed-${kind}`;
  const time = document.createElement("time");
  time.dateTime = timestamp;
  time.textContent = new Date(timestamp).toLocaleTimeString(undefined, { minute: "2-digit", second: "2-digit" });
  const text = document.createElement("span");
  text.textContent = message;
  item.append(time, text);
  list.append(item);
  while (list.children.length > 40) list.firstElementChild.remove();
  list.scrollTop = list.scrollHeight;
}

function setAgentState(agentId, nextState) {
  const node = document.querySelector(`[data-pipeline-agent="${CSS.escape(agentId)}"]`);
  if (!node) return;
  node.dataset.state = nextState;
  const status = node.querySelector(".pipeline-agent-status");
  const statusLabels = {
    queued: "Queued",
    active: "Thinking",
    complete: "Complete",
    revision: "Revision pass",
    error: "Stopped",
  };
  status.textContent = statusLabels[nextState] || nextState;
  if (nextState === "active" || nextState === "revision") {
    state.activeRun.selectedAgentId = agentId;
    renderAgentInspection(agentId);
  }
}

function buildPipeline(agents) {
  const list = byId("pipeline-agent-list");
  list.replaceChildren();
  state.activeRun.agentOutputs = {};
  agents.forEach((agent, index) => {
    if (!agent || typeof agent.id !== "string" || !/^[a-z0-9_]{1,50}$/.test(agent.id)) return;
    const wrapper = document.createElement("div");
    wrapper.className = "pipeline-agent-wrap";
    const button = document.createElement("button");
    button.className = "pipeline-agent";
    button.type = "button";
    button.dataset.pipelineAgent = agent.id;
    button.dataset.testid = `pipeline-agent-${agent.id}`;
    button.dataset.state = "queued";
    button.setAttribute("aria-label", `Inspect ${agent.name || agent.id}`);
    const avatar = document.createElement("span");
    avatar.className = "pipeline-avatar";
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = initials(agent.name || agent.id);
    const copy = document.createElement("span");
    copy.className = "pipeline-copy";
    const name = document.createElement("strong");
    name.textContent = agent.name || agent.id;
    const role = document.createElement("small");
    role.textContent = agent.role || "CrewAI specialist";
    const status = document.createElement("small");
    status.className = "pipeline-agent-status";
    status.textContent = "Queued";
    copy.append(name, role, status);
    button.append(avatar, copy);
    wrapper.append(button);
    if (index < agents.length - 1) {
      const connector = document.createElement("span");
      connector.className = "pipeline-connector";
      connector.setAttribute("aria-hidden", "true");
      wrapper.append(connector);
    }
    list.append(wrapper);
    state.activeRun.agentOutputs[agent.id] = {
      name: agent.name || agent.id,
      role: agent.role || "",
      content: "",
      metrics: null,
      state: "queued",
    };
  });
  byId("pipeline-gate").dataset.state = "complete";
  byId("pipeline-gate-status").textContent = "Validated";
}

function renderAgentInspection(agentId) {
  const agent = state.activeRun?.agentOutputs?.[agentId];
  if (!agent) return;
  state.activeRun.selectedAgentId = agentId;
  document.querySelectorAll(".pipeline-agent").forEach((node) => {
    node.setAttribute("aria-pressed", String(node.dataset.pipelineAgent === agentId));
  });
  byId("inspection-title").textContent = `${agent.name} · ${agent.role}`;
  const metrics = agent.metrics;
  if (metrics) {
    const tokenParts = [];
    if (Number.isFinite(metrics.input_tokens)) tokenParts.push(`${metrics.input_tokens} input`);
    if (Number.isFinite(metrics.output_tokens)) tokenParts.push(`${metrics.output_tokens} output`);
    byId("inspection-meta").textContent = [
      Number.isFinite(metrics.latency_ms) ? `${Math.round(metrics.latency_ms)} ms` : "Latency unavailable",
      tokenParts.length ? tokenParts.join(" · ") : "Token count unavailable",
      state.activeRun.record?.telemetry?.guardrail_check?.status
        ? `Guardrail: ${state.activeRun.record.telemetry.guardrail_check.status}`
        : "Guardrail check pending",
    ].join(" · ");
  } else {
    byId("inspection-meta").textContent = agent.state === "active"
      ? "Thinking · streamed output will appear below"
      : "Waiting for agent lifecycle metrics";
  }
  byId("inspection-output").textContent = agent.content || "No output streamed for this stage yet.";
}

function updateElapsed() {
  const activeRun = state.activeRun;
  if (!activeRun?.startedAt) return;
  const elapsed = Math.max(0, (Date.now() - activeRun.startedAt) / 1000);
  byId("elapsed-time").textContent = `${elapsed.toFixed(1)}s`;
}

function beginOrchestration(payload) {
  state.activeRun = {
    payload,
    agentOutputs: {},
    record: null,
    selectedAgentId: null,
    revisionRequested: false,
    startedAt: Date.now(),
    controller: new AbortController(),
    terminal: false,
  };
  byId("orchestration-title").textContent = "Starting CrewAI workflow";
  byId("orchestration-summary").textContent = `${payload.workflow.replaceAll("_", " ")} · ${payload.product_name}`;
  byId("pipeline-agent-list").replaceChildren();
  byId("gate-connector").classList.remove("is-transmitting");
  byId("pipeline-gate").dataset.state = "queued";
  byId("pipeline-gate-status").textContent = "Queued";
  byId("revision-loop").classList.remove("is-active");
  byId("live-feed").replaceChildren();
  byId("inspection-title").textContent = "Select an agent stage";
  byId("inspection-meta").textContent = "Live output appears as events arrive.";
  byId("inspection-output").textContent = "";
  byId("stream-state").textContent = "Connecting";
  byId("cancel-run").disabled = false;
  byId("cancel-run").textContent = "Cancel run";
  byId("view-final-brief").disabled = true;
  if (!byId("orchestration-dialog").open) byId("orchestration-dialog").showModal();
  state.activeRun.startedAt = null;
  window.clearInterval(state.elapsedTimer);
  state.elapsedTimer = null;
}

function handleRunEvent(event) {
  const active = state.activeRun;
  if (!active) return;
  const timestamp = event.timestamp || new Date().toISOString();
  switch (event.type) {
    case "run_started":
      active.startedAt = new Date(event.timestamp || Date.now()).getTime();
      byId("orchestration-title").textContent = `${event.workflow} · live orchestration`;
      byId("orchestration-summary").textContent = `${event.product_name} · validated by the server; CrewAI Flow started`;
      byId("stream-state").textContent = "Live";
      buildPipeline(event.agents || []);
      appendFeed("Input validated and global/IP quota approved.", "gate", timestamp);
      appendFeed("CrewAI Flow started; waiting for real agent lifecycle events.", "event", timestamp);
      state.elapsedTimer = window.setInterval(updateElapsed, 250);
      updateElapsed();
      break;
    case "agent_started": {
      const agent = active.agentOutputs[event.agent_id];
      if (!agent) break;
      const previousIndex = [...byId("pipeline-agent-list").children].findIndex((item) => item.querySelector(".pipeline-agent")?.dataset.pipelineAgent === event.agent_id) - 1;
      const previousConnector = previousIndex >= 0
        ? byId("pipeline-agent-list").children[previousIndex]?.querySelector(".pipeline-connector")
        : byId("gate-connector");
      if (previousConnector) previousConnector.classList.add("is-transmitting");
      const isRevision = active.revisionRequested && event.agent_id === "copywriter";
      agent.state = isRevision ? "revision" : "active";
      setAgentState(event.agent_id, agent.state);
      appendFeed(
        isRevision ? `${event.agent} started the targeted revision pass.` : `${event.agent} started: ${event.role}.`,
        isRevision ? "revision" : "agent",
        timestamp,
      );
      break;
    }
    case "agent_token": {
      const agent = active.agentOutputs[event.agent_id];
      if (!agent || typeof event.text !== "string") break;
      agent.content += event.text;
      if (active.selectedAgentId === event.agent_id) byId("inspection-output").textContent = agent.content;
      break;
    }
    case "agent_completed": {
      const agent = active.agentOutputs[event.agent_id];
      if (!agent) break;
      agent.state = "complete";
      agent.metrics = event.metrics || null;
      setAgentState(event.agent_id, "complete");
      appendFeed(`${event.agent} completed and handed off structured output.`, "agent", timestamp);
      if (active.selectedAgentId === event.agent_id) renderAgentInspection(event.agent_id);
      break;
    }
    case "revision_requested":
      active.revisionRequested = true;
      byId("revision-loop").classList.add("is-active");
      appendFeed(event.message || "Editor requested a targeted revision.", "revision", timestamp);
      break;
    case "revision_started":
      if (event.agent_id && active.agentOutputs[event.agent_id]) {
        const revisingAgent = active.agentOutputs[event.agent_id];
        revisingAgent.previousContent = revisingAgent.content;
        revisingAgent.content = "";
        revisingAgent.state = "revision";
        setAgentState(event.agent_id, "revision");
      }
      appendFeed(event.message || "Copywriter began the single revision pass.", "revision", timestamp);
      break;
    case "revision_completed":
      if (event.agent_id && active.agentOutputs[event.agent_id]) {
        active.agentOutputs[event.agent_id].metrics = event.metrics || null;
        active.agentOutputs[event.agent_id].state = "complete";
        setAgentState(event.agent_id, "complete");
        renderAgentInspection(event.agent_id);
      }
      appendFeed("Copywriter completed the targeted revision.", "revision", timestamp);
      break;
    case "rendering_final_brief":
      appendFeed(event.message || "Rendering the final brief.", "gate", timestamp);
      break;
    case "metrics_warning":
      appendFeed(event.message, "warning", timestamp);
      break;
    case "run_complete":
      active.record = event.record;
      active.terminal = true;
      state.latestRecord = event.record;
      window.clearInterval(state.elapsedTimer);
      state.elapsedTimer = null;
      byId("orchestration-title").textContent = "Workflow complete";
      byId("stream-state").textContent = "Complete";
      byId("cancel-run").disabled = true;
      byId("cancel-run").textContent = "Completed";
      byId("view-final-brief").disabled = false;
      byId("orchestration-privacy").textContent = event.record.metrics_persisted
        ? "Run prompts and outputs are saved only in this browser. Server-side telemetry is aggregate and content-free."
        : "Run is complete and local to this browser; aggregate server metrics could not be saved.";
      appendFeed("Final brief assembled; guardrail telemetry recorded.", "complete", timestamp);
      saveLocalRun(event.record);
      loadDashboard();
      break;
    case "run_cancelled":
      finishRunWithError(event.message || "Run cancelled.", "Cancelled");
      break;
    case "run_error":
      finishRunWithError(event.message || "The workflow failed.", "Failed");
      break;
    default:
      break;
  }
}

function finishRunWithError(message, status) {
  const active = state.activeRun;
  if (!active || active.terminal) return;
  active.terminal = true;
  Object.entries(active.agentOutputs).forEach(([agentId, agent]) => {
    if (agent.state === "active" || agent.state === "revision") {
      agent.state = "error";
      setAgentState(agentId, "error");
    }
  });
  window.clearInterval(state.elapsedTimer);
  state.elapsedTimer = null;
  byId("orchestration-title").textContent = status;
  byId("stream-state").textContent = status;
  byId("cancel-run").disabled = true;
  byId("cancel-run").textContent = status;
  appendFeed(message, "warning");
  showToast(message, true);
  loadDashboard();
}

function cancelActiveRun() {
  if (!state.activeRun || state.activeRun.terminal) return;
  byId("cancel-run").disabled = true;
  byId("cancel-run").textContent = "Stopping…";
  state.activeRun.controller.abort();
}

async function consumeRunStream(payload) {
  const active = state.activeRun;
  if (!active) return;
  const response = await fetch("/api/runs/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(payload),
    signal: active.controller.signal,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || `Run request failed (${response.status}).`);
  }
  if (!response.body) throw new Error("This browser does not support streamed workflow responses.");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  const processFrames = () => {
    let separator;
    while ((separator = buffer.indexOf("\n\n")) !== -1) {
      const frame = buffer.slice(0, separator);
      buffer = buffer.slice(separator + 2);
      let eventType = "message";
      const data = [];
      frame.split(/\r?\n/).forEach((line) => {
        if (line.startsWith(":")) return;
        if (line.startsWith("event:")) eventType = line.slice(6).trim();
        if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
      });
      if (!data.length) continue;
      try {
        const event = JSON.parse(data.join("\n"));
        if (!event.type) event.type = eventType;
        handleRunEvent(event);
      } catch {
        throw new Error("The server sent an invalid workflow event.");
      }
    }
  };
  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    processFrames();
    if (done) break;
  }
  if (buffer.trim()) {
    buffer += "\n\n";
    processFrames();
  }
  if (!state.activeRun?.terminal) throw new Error("The workflow stream ended before a final result arrived.");
}

function markdownForRecord(record) {
  const sections = record.outputs.map((output) => `## ${output.title}\n\n${output.content}`);
  const telemetry = record.telemetry || {};
  const guardrail = telemetry.guardrail_check || {};
  sections.push(
    "## Run telemetry",
    `- Workflow: ${record.workflow}`,
    `- Product/category: ${record.product_name}`,
    `- Latency: ${Number.isFinite(telemetry.total_latency_ms) ? `${telemetry.total_latency_ms} ms` : "Unavailable"}`,
    `- Tokens: ${Number.isFinite(telemetry.token_usage?.total_tokens) ? telemetry.token_usage.total_tokens : "Unavailable"}`,
    `- Guardrail: ${guardrail.status || "Unavailable"}`,
    "",
    "Human review recommended before use.",
  );
  return `# ${record.workflow} · ${record.product_name}\n\n${sections.join("\n\n")}`;
}

function exportRecord(record, download = false) {
  if (!record) return;
  const markdown = markdownForRecord(record);
  if (!download) {
    navigator.clipboard.writeText(markdown)
      .then(() => showToast("Brief copied as Markdown."))
      .catch(() => showToast("Clipboard access is unavailable in this browser.", true));
    return;
  }
  const blob = new Blob([markdown], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `${record.workflow_id}-${record.id.slice(0, 8)}.md`;
  anchor.click();
  URL.revokeObjectURL(url);
}

async function loadDigestStatus() {
  const badge = byId("digest-status-badge");
  try {
    const digest = await api("/api/digest/status");
    badge.textContent = digest.enabled ? "Scheduled" : "Temporarily paused";
    badge.classList.toggle("is-ready", digest.enabled);
    byId("digest-schedule").textContent = digest.enabled
      ? digest.schedule
      : "Morning email delivery is paused while the cron job is restored.";
    const list = byId("digest-preview-list");
    list.replaceChildren();
    digest.preview.forEach((item) => {
      const line = document.createElement("li");
      line.textContent = item;
      list.append(line);
    });
    byId("digest-note").textContent = digest.enabled
      ? "The recipient is configured privately on the server; the address is not shown here."
      : "We're working to restore the schedule. This preview never sends email.";
  } catch {
    badge.textContent = "Status unavailable";
    badge.classList.remove("is-ready");
  }
}

document.addEventListener("click", (event) => {
  if (!event.target.closest(".workspace-menu-wrap, .profile-menu-wrap")) closePopovers();
  if (event.target.closest("#workspace-switcher")) togglePopover("workspace-switcher", "workspace-popover");
  if (event.target.closest("#profile-menu")) togglePopover("profile-menu", "profile-popover");
  const infoButton = event.target.closest("[data-info-dialog]");
  if (infoButton) openInfoDialog(infoButton.dataset.infoDialog);
  const infoViewButton = event.target.closest("[data-dialog-view]");
  if (infoViewButton) {
    byId("info-dialog").close();
    setView(infoViewButton.dataset.dialogView);
  }
  if (event.target.closest("[data-close-info]")) byId("info-dialog").close();
  if (event.target.closest("[data-action='clear-local-history']")) clearLocalHistory();
  const viewButton = event.target.closest("[data-view-target]");
  if (viewButton) setView(viewButton.dataset.viewTarget);
  const openButton = event.target.closest("[data-open-run]");
  if (openButton) openRunDialog(openButton.dataset.openRun);
  const scenarioButton = event.target.closest("[data-scenario]");
  if (scenarioButton) applyScenario(scenarioButton.dataset.scenario);
  const historyButton = event.target.closest("[data-view-run]");
  if (historyButton) {
    const record = state.localRuns.find((item) => item.id === historyButton.dataset.viewRun);
    if (record) showResults(record);
  }
  if (event.target.closest("[data-close-dialog]")) byId("run-dialog").close();
  if (event.target.closest("[data-close-result]")) byId("result-dialog").close();
  if (event.target.closest("#close-orchestration")) {
    if (state.activeRun && !state.activeRun.terminal) cancelActiveRun();
    else byId("orchestration-dialog").close();
  }
  if (event.target.closest("[data-pipeline-agent]")) {
    renderAgentInspection(event.target.closest("[data-pipeline-agent]").dataset.pipelineAgent);
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  const hasOpenPopover = ["workspace-popover", "profile-popover"]
    .some((id) => !byId(id).hidden);
  if (!hasOpenPopover) return;
  event.preventDefault();
  closePopovers(true);
});

byId("info-dialog").addEventListener("click", (event) => {
  if (event.target === event.currentTarget) event.currentTarget.close();
});

byId("workflow-select").addEventListener("change", (event) => renderFormFields(event.target.value));
byId("workflow-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  if (!form.reportValidity()) return;
  if (state.llmConfigured !== true) {
    showToast(state.llmConfigured === false
      ? "LLM_API_KEY is not set"
      : "The app connection is not ready. Check the server and try again.", true);
    return;
  }
  const button = byId("run-submit");
  const payload = getFormPayload(form);
  button.disabled = true;
  button.textContent = "Connecting to CrewAI…";
  byId("run-dialog").close();
  beginOrchestration(payload);
  try {
    await consumeRunStream(payload);
  } catch (error) {
    if (error.name === "AbortError") {
      finishRunWithError("Run cancelled from this browser.", "Cancelled");
    } else {
      finishRunWithError(error.message, "Failed");
    }
  } finally {
    button.disabled = false;
    button.innerHTML = 'Run this crew <span class="button-arrow">↗</span>';
  }
});

byId("cancel-run").addEventListener("click", cancelActiveRun);
byId("orchestration-dialog").addEventListener("cancel", (event) => {
  if (state.activeRun && !state.activeRun.terminal) {
    event.preventDefault();
    cancelActiveRun();
  }
});
byId("view-final-brief").addEventListener("click", () => {
  if (!state.activeRun?.record) return;
  byId("orchestration-dialog").close();
  showResults(state.activeRun.record);
});
byId("copy-markdown").addEventListener("click", () => exportRecord(state.latestRecord));
byId("download-brief").addEventListener("click", () => exportRecord(state.latestRecord, true));
byId("clear-history").addEventListener("click", clearLocalHistory);
loadLocalRuns();
loadDashboard();
