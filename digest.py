from __future__ import annotations

import html
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Any

from email_service import (
    DigestAlreadySent,
    DigestConfigurationError,
    send_digest_email,
)
from storage import RunStore


IST = ZoneInfo("Asia/Kolkata")
WORKFLOW_NAMES = {
    "product_launch": "Product launch",
    "pricing": "Pricing review",
    "reviews": "Review analysis",
    "marketing": "Campaign planner",
    "competitors": "Competitor brief",
}


def build_digest(records: list[dict[str, Any]], now: datetime) -> tuple[str, str, str]:
    local_date = now.astimezone(IST).strftime("%d %b %Y")
    subject = f"CrewCommerce morning metrics · {local_date}"
    counts: dict[str, int] = {}
    for record in records:
        workflow_id = record["workflow_id"]
        counts[workflow_id] = counts.get(workflow_id, 0) + 1

    passed = sum(record["guardrail_status"] == "pass" for record in records)
    average_latency = (
        round(sum(record["total_latency_ms"] for record in records) / len(records))
        if records
        else None
    )
    known_token_counts = [
        record["token_usage"]["total_tokens"]
        for record in records
        if record["token_usage"]["total_tokens"] is not None
    ]
    known_costs = [
        record["estimated_cost_usd"]
        for record in records
        if record["estimated_cost_usd"] is not None
    ]
    workflow_lines = [
        f"- {WORKFLOW_NAMES[key]}: {count}"
        for key, count in sorted(counts.items())
    ]
    text_lines = [
        f"CrewCommerce Studio · Morning metrics · {local_date}",
        "",
        f"Completed runs in the previous 24 hours: {len(records)}",
        f"Guardrail checks passed: {passed}/{len(records)}" if records else "Guardrail checks: no runs",
        f"Average run latency: {average_latency} ms" if average_latency is not None else "Average run latency: —",
        (
            f"Reported tokens: {sum(known_token_counts)}"
            if known_token_counts
            else "Reported tokens: unavailable"
        ),
        (
            f"Estimated cost: ${sum(known_costs):.6f}"
            if known_costs and len(known_costs) == len(records)
            else "Estimated cost: unavailable or not configured"
        ),
        "",
        "Workflow mix:",
        *(workflow_lines or ["- No completed workflows."]),
        "",
        "No visitor prompts, product names, or generated content are included in this digest.",
        "Advisory drafts only. Human review is recommended before use.",
    ]
    rows = "".join(
        f"<li>{html.escape(WORKFLOW_NAMES[key])}: {count}</li>"
        for key, count in sorted(counts.items())
    )
    token_summary = (
        str(sum(known_token_counts))
        if known_token_counts
        else "Unavailable"
    )
    cost_summary = (
        f"${sum(known_costs):.6f}"
        if known_costs and len(known_costs) == len(records)
        else "Unavailable"
    )
    latency_summary = f"{average_latency:,} ms" if average_latency is not None else "—"
    html_content = (
        "<!doctype html><html><body style=\"margin:0;background:#f4f6f1;color:#23332b;"
        "font-family:Arial,sans-serif\"><main style=\"max-width:680px;margin:24px auto;padding:24px;"
        "background:#fff;border:1px solid #e1e7df;border-radius:12px\">"
        "<p style=\"color:#718078;font-size:12px;letter-spacing:1px\">CREWCOMMERCE STUDIO</p>"
        f"<h1 style=\"font-size:24px\">Morning metrics · {html.escape(local_date)}</h1>"
        f"<p>{len(records)} completed workflow(s) in the previous 24 hours.</p>"
        "<ul>"
        f"<li>Guardrail pass rate: {passed}/{len(records) if records else 0}</li>"
        f"<li>Average latency: {html.escape(latency_summary)}</li>"
        f"<li>Reported tokens: {html.escape(token_summary)}</li>"
        f"<li>Estimated cost: {html.escape(cost_summary)}</li>"
        "</ul>"
        f"<h2>Workflow mix</h2><ul>{rows or '<li>No completed workflows.</li>'}</ul>"
        "<hr><p style=\"color:#718078;font-size:12px\">Aggregate telemetry only. "
        "No visitor prompts, product names, or generated content are included. "
        "Human review is recommended before use.</p></main></body></html>"
    )
    return subject, "\n".join(text_lines), html_content


def send_morning_digest(store: RunStore, now: datetime | None = None) -> dict[str, int | str]:
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    day_key = current.astimezone(IST).date().isoformat()
    if not store.claim_digest(day_key):
        raise DigestAlreadySent("The morning digest has already been sent for this day.")

    try:
        records = store.recent_metrics(current - timedelta(hours=24), current)
        subject, text_content, html_content = build_digest(records, current)
        send_digest_email(subject, text_content, html_content)
        store.complete_digest(day_key)
    except Exception:
        store.release_digest(day_key)
        raise

    return {"status": "sent", "run_count": len(records), "date": day_key}
