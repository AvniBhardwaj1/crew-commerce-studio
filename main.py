from __future__ import annotations

import asyncio
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import queue
import secrets
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from redis.exceptions import RedisError

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

from digest import send_morning_digest
from email_service import (
    DigestAlreadySent,
    DigestConfigurationError,
    DigestDeliveryError,
    digest_email_configured,
)
from engine import AGENT_CATALOG, WorkflowConfigurationError, WorkflowCancelled, get_workflows
from guardrails import benchmark_summary
from markdown_utils import render_markdown
from orchestration import execute_workflow_flow
from security import (
    BodyLimitMiddleware,
    HTTPSOnlyMiddleware,
    OriginCheckMiddleware,
    SecurityHeadersMiddleware,
)
from settings import Settings
from storage import RunStore, StoreConfigurationError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("crew-commerce-studio")

STATIC = ROOT / "static"
DATA = ROOT / "data"
settings = Settings.from_env()
metrics_path = Path(os.getenv("METRICS_PATH", str(DATA / "run_metrics.json")))
store = RunStore(
    metrics_path,
    production=settings.production,
    redis_url=settings.redis_url,
    encryption_key=settings.data_encryption_key,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_production()
    store.initialize()
    try:
        yield
    finally:
        store.close()


app = FastAPI(
    title="CrewCommerce Studio",
    version="1.0.0",
    debug=False,
    docs_url=None if settings.production else "/docs",
    redoc_url=None if settings.production else "/redoc",
    openapi_url=None if settings.production else "/openapi.json",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    workflow: Literal["product_launch", "pricing", "reviews", "marketing", "competitors"]
    product_name: str = Field(min_length=2, max_length=120)
    context: str = Field(min_length=8, max_length=3000)
    current_price: float | None = Field(default=None, gt=0, le=1_000_000, allow_inf_nan=False)
    unit_cost: float | None = Field(default=None, gt=0, le=1_000_000, allow_inf_nan=False)
    competitor_price: float | None = Field(default=None, gt=0, le=1_000_000, allow_inf_nan=False)
    goal: str | None = Field(default=None, max_length=300)
    channels: list[Literal["Email", "Instagram", "TikTok", "Paid search"]] = Field(
        default_factory=list,
        max_length=4,
    )

    @field_validator("product_name", "context")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("channels")
    @classmethod
    def reject_duplicate_channels(
        cls,
        value: list[Literal["Email", "Instagram", "TikTok", "Paid search"]],
    ) -> list[Literal["Email", "Instagram", "TikTok", "Paid search"]]:
        if len(set(value)) != len(value):
            raise ValueError("Channels must not contain duplicates.")
        return value


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, __: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": "Invalid request payload."}, status_code=422)


@app.exception_handler(Exception)
async def unexpected_error_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled API error", exc_info=(type(exc), exc, exc.__traceback__))
    return JSONResponse({"detail": "Internal server error."}, status_code=500)


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


def _client_ip(request: Request) -> str:
    peer_ip = request.client.host if request.client else "unknown"
    if settings.production and settings.trust_proxy_headers:
        forwarded_for = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
        if forwarded_for:
            try:
                return str(ipaddress.ip_address(forwarded_for))
            except ValueError:
                logger.warning("Ignoring malformed X-Forwarded-For value.")
    return peer_ip


@app.get("/api/health")
def health() -> dict:
    key_present = bool(os.getenv("LLM_API_KEY", "").strip())
    return {
        "status": "ok" if key_present else "configuration_required",
        "mode": "crewai" if key_present else "unconfigured",
        "crew_enabled": key_present,
        "configuration_error": None if key_present else "LLM_API_KEY is not set",
    }


@app.get("/api/workflows")
def workflows() -> dict:
    return {"workflows": get_workflows(), "agents": AGENT_CATALOG}


@app.get("/api/dashboard")
def dashboard() -> dict:
    try:
        daily_remaining = store.remaining_daily_runs()
    except (RedisError, StoreConfigurationError):
        logger.exception("Could not read the global workflow quota")
        raise HTTPException(status_code=503, detail="Workflow quota status is temporarily unavailable.")
    return {
        "workflow_count": len(get_workflows()),
        "agent_count": len(AGENT_CATALOG),
        "llm_configured": bool(os.getenv("LLM_API_KEY", "").strip()),
        "daily_quota": {
            "limit": store.global_daily_limit,
            "remaining": daily_remaining,
        },
        "guardrail_benchmark": benchmark_summary(),
    }


@app.post("/api/runs/stream")
def create_run_stream(request: RunRequest, http_request: Request) -> StreamingResponse:
    if not os.getenv("LLM_API_KEY", "").strip():
        raise HTTPException(status_code=503, detail="LLM_API_KEY is not set")

    rate_limit_key = (settings.cron_secret or "development-rate-limit-key").encode("utf-8")
    ip_digest = hmac.new(
        rate_limit_key,
        _client_ip(http_request).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    try:
        limit_name, retry_after = store.consume_run_quota(ip_digest)
    except (RedisError, StoreConfigurationError):
        logger.exception("Run quota storage is unavailable")
        raise HTTPException(status_code=503, detail="Workflow runs are temporarily unavailable.")
    if limit_name:
        raise HTTPException(
            status_code=429,
            detail="Workflow run limit reached. Please try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    payload = request.model_dump()
    workflow = next(item for item in get_workflows() if item["id"] == payload["workflow"])
    run_id = str(uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    events: queue.Queue[dict[str, Any]] = queue.Queue()
    cancelled = threading.Event()

    def publish(event: dict[str, Any]) -> None:
        events.put(event)

    def execute() -> None:
        publish({
            "type": "run_started",
            "run_id": run_id,
            "workflow_id": payload["workflow"],
            "workflow": workflow["name"],
            "product_name": payload["product_name"],
            "agents": workflow["agent_sequence"],
            "timestamp": created_at,
            "message": "Input validated and quota approved; starting the CrewAI Flow.",
        })
        try:
            execution = execute_workflow_flow(payload, run_id, publish, cancelled)
            if not execution.outputs or len(execution.outputs) > 5:
                raise RuntimeError("The workflow returned an invalid result.")
            safe_outputs = []
            for output in execution.outputs:
                content = str(output.get("content", "")).strip()
                if not content or len(content) > 16_000:
                    raise RuntimeError("The workflow returned an invalid result.")
                safe_outputs.append({
                    "agent_id": str(output.get("agent_id", ""))[:50],
                    "agent": str(output.get("agent", "CrewAI agent"))[:100],
                    "name": str(output.get("name", "Agent"))[:50],
                    "title": str(output.get("title", "Agent output"))[:100],
                    "content": content,
                    "content_html": render_markdown(content),
                })

            telemetry = execution.telemetry
            metric_record = {
                "run_id": run_id,
                "workflow_id": payload["workflow"],
                "created_at": created_at,
                "total_latency_ms": int(telemetry["total_latency_ms"]),
                "token_usage": telemetry["token_usage"],
                "estimated_cost_usd": telemetry["estimated_cost_usd"],
                "guardrail_status": telemetry["guardrail_check"]["status"],
                "revision_passes": int(telemetry["revision_passes"]),
                "agents": [
                    {
                        "agent_id": agent["agent_id"],
                        "latency_ms": int(agent["latency_ms"]),
                        "input_tokens": agent["input_tokens"],
                        "output_tokens": agent["output_tokens"],
                    }
                    for agent in telemetry["agents"]
                ],
            }
            metrics_persisted = True
            try:
                store.save_metrics(metric_record)
            except (OSError, ValueError, RedisError, StoreConfigurationError):
                metrics_persisted = False
                logger.exception("Could not persist anonymized workflow metrics")

            record = {
                "id": run_id,
                "workflow": workflow["name"],
                "workflow_id": payload["workflow"],
                "product_name": payload["product_name"],
                "status": "Completed",
                "mode": "crewai",
                "created_at": created_at,
                "input": payload,
                "outputs": safe_outputs,
                "telemetry": telemetry,
                "metrics_persisted": metrics_persisted,
            }
            if not metrics_persisted:
                publish({
                    "type": "metrics_warning",
                    "message": "Run completed, but aggregate system metrics could not be saved.",
                })
            publish({"type": "run_complete", "record": record})
        except WorkflowCancelled:
            publish({"type": "run_cancelled", "message": "The workflow was cancelled."})
        except WorkflowConfigurationError:
            logger.exception("CrewAI workflow configuration failed")
            publish({
                "type": "run_error",
                "message": "The configured CrewAI provider could not start this workflow.",
            })
        except Exception:
            logger.exception("CrewAI workflow execution failed")
            publish({
                "type": "run_error",
                "message": "The CrewAI run failed. Check provider setup and server logs.",
            })
        finally:
            publish({"type": "stream_end"})

    async def stream_events():
        worker = threading.Thread(target=execute, name=f"crew-run-{run_id}", daemon=True)
        worker.start()
        try:
            while True:
                if await http_request.is_disconnected():
                    cancelled.set()
                    break
                try:
                    event = await asyncio.to_thread(events.get, True, 0.5)
                except queue.Empty:
                    if not worker.is_alive():
                        break
                    yield ": keep-alive\n\n"
                    continue
                event_type = event.get("type", "message")
                data = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
                yield f"event: {event_type}\ndata: {data}\n\n"
                if event_type == "stream_end":
                    break
        finally:
            cancelled.set()
            if worker.is_alive():
                worker.join(timeout=1)

    return StreamingResponse(
        stream_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/digest/status")
def digest_status() -> dict[str, Any]:
    configured = digest_email_configured()
    return {
        "enabled": configured and bool(settings.cron_secret),
        "email_provider_configured": configured,
        "recipient_configured": bool(os.getenv("DIGEST_RECIPIENT_EMAIL", "").strip()),
        "schedule": "Daily at 8:30 AM IST",
        "preview": [
            "Aggregate workflow counts and mix",
            "Guardrail pass rate and measured latency",
            "Token and cost metrics when reported",
        ],
    }


@app.post("/api/admin/send-digest")
async def admin_send_digest(request: Request) -> dict[str, int | str]:
    if not settings.cron_secret:
        raise HTTPException(status_code=503, detail="Digest administration is not configured.")
    authorization = request.headers.get("authorization", "")
    supplied = authorization[7:].strip() if authorization.startswith("Bearer ") else ""
    if not secrets.compare_digest(supplied, settings.cron_secret):
        raise HTTPException(status_code=401, detail="Unauthorized.")
    body = await request.body()
    if body and body.strip() != b"{}":
        raise HTTPException(status_code=422, detail="The digest endpoint does not accept recipient data.")
    try:
        return send_morning_digest(store)
    except DigestConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except DigestAlreadySent as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except (DigestDeliveryError, RedisError, StoreConfigurationError):
        logger.exception("Morning digest delivery failed")
        raise HTTPException(status_code=502, detail="The morning digest could not be sent.")


app.add_middleware(
    HTTPSOnlyMiddleware,
    production=settings.production,
    trust_proxy_headers=settings.trust_proxy_headers,
)
if settings.production:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins) if settings.production else ["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(
    OriginCheckMiddleware,
    production=settings.production,
    allowed_origins=settings.allowed_origins,
)
app.add_middleware(BodyLimitMiddleware, max_bytes=8_192)
app.add_middleware(SecurityHeadersMiddleware, production=settings.production)
