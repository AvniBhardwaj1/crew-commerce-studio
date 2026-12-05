from __future__ import annotations

import json
import math
import os
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


class StoreConfigurationError(RuntimeError):
    pass


class RunStore:
    retention_seconds = 30 * 24 * 60 * 60
    per_ip_hourly_limit = 3
    global_hourly_limit = 15
    global_daily_limit = 40
    max_metric_records = 1_200
    workflow_ids = {"product_launch", "pricing", "reviews", "marketing", "competitors"}
    agent_ids = {
        "market_researcher",
        "copywriter",
        "editor",
        "pricing_analyst",
        "risk_analyst",
        "feedback_analyst",
        "marketing_strategist",
        "competitor_analyst",
    }

    def __init__(
        self,
        metrics_path: Path,
        *,
        production: bool = False,
        redis_url: str = "",
        encryption_key: str = "",
    ) -> None:
        self.metrics_path = Path(metrics_path)
        self.production = production
        self.redis_url = redis_url
        self.encryption_key = encryption_key
        self.redis: Any | None = None
        self.cipher: Any | None = None
        self._file_lock = threading.Lock()
        self._counter_lock = threading.Lock()
        self._local_counts: dict[str, tuple[int, float]] = {}
        self._digest_lock = threading.Lock()
        self._local_digest_claims: set[str] = set()

    def initialize(self) -> None:
        if self.production and (not self.redis_url or not self.encryption_key):
            raise StoreConfigurationError(
                "Production metric storage requires REDIS_URL and DATA_ENCRYPTION_KEY."
            )
        if self.encryption_key:
            from cryptography.fernet import Fernet

            try:
                self.cipher = Fernet(self.encryption_key.encode("ascii"))
            except (ValueError, UnicodeEncodeError) as exc:
                raise StoreConfigurationError("DATA_ENCRYPTION_KEY is invalid.") from exc
        if self.redis_url:
            from redis import Redis
            from redis.exceptions import RedisError

            self.redis = Redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=3,
                socket_timeout=3,
                health_check_interval=30,
            )
            try:
                self.redis.ping()
            except RedisError as exc:
                raise StoreConfigurationError("Could not connect to configured Redis storage.") from exc

    def close(self) -> None:
        if self.redis is not None:
            self.redis.close()

    def _encode(self, record: dict[str, Any]) -> str:
        value = json.dumps(record, separators=(",", ":"), allow_nan=False).encode("utf-8")
        return self.cipher.encrypt(value).decode("ascii") if self.cipher else value.decode("utf-8")

    def _decode(self, value: str) -> dict[str, Any]:
        raw = value.encode("ascii") if self.cipher else value.encode("utf-8")
        if self.cipher:
            raw = self.cipher.decrypt(raw)
        record = json.loads(raw.decode("utf-8"))
        if not isinstance(record, dict):
            raise ValueError("Stored metric record must be an object.")
        return self._sanitize_metrics(record)

    @staticmethod
    def _optional_count(value: Any, label: str) -> int | None:
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{label} must be a non-negative integer or null.")
        return value

    def _sanitize_metrics(self, record: dict[str, Any]) -> dict[str, Any]:
        allowed = {
            "run_id",
            "workflow_id",
            "created_at",
            "total_latency_ms",
            "token_usage",
            "estimated_cost_usd",
            "guardrail_status",
            "revision_passes",
            "agents",
        }
        if set(record) != allowed:
            raise ValueError("Metric record contains unexpected or missing fields.")
        if not isinstance(record["workflow_id"], str) or record["workflow_id"] not in self.workflow_ids:
            raise ValueError("Metric workflow is not recognized.")
        if not isinstance(record["run_id"], str) or len(record["run_id"]) > 64:
            raise ValueError("Metric run identifier is invalid.")
        timestamp = datetime.fromisoformat(str(record["created_at"]).replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            raise ValueError("Metric timestamp must include a timezone.")

        latency = record["total_latency_ms"]
        if isinstance(latency, bool) or not isinstance(latency, int) or latency < 0:
            raise ValueError("Metric latency must be a non-negative integer.")
        usage = record["token_usage"]
        if not isinstance(usage, dict) or set(usage) != {"input_tokens", "output_tokens", "total_tokens"}:
            raise ValueError("Metric token usage has an invalid shape.")
        token_usage = {
            key: self._optional_count(value, key)
            for key, value in usage.items()
        }
        cost = record["estimated_cost_usd"]
        if cost is not None and (
            isinstance(cost, bool)
            or not isinstance(cost, (int, float))
            or not math.isfinite(cost)
            or cost < 0
        ):
            raise ValueError("Estimated cost must be a non-negative number or null.")
        if (
            not isinstance(record["guardrail_status"], str)
            or record["guardrail_status"] not in {"pass", "review"}
        ):
            raise ValueError("Guardrail status is invalid.")
        revision_passes = record["revision_passes"]
        if isinstance(revision_passes, bool) or not isinstance(revision_passes, int) or revision_passes not in {0, 1}:
            raise ValueError("Revision pass count is invalid.")
        agents = record["agents"]
        if not isinstance(agents, list) or len(agents) > 6:
            raise ValueError("Agent metrics have an invalid shape.")
        safe_agents = []
        for item in agents:
            if not isinstance(item, dict) or set(item) != {
                "agent_id", "latency_ms", "input_tokens", "output_tokens"
            }:
                raise ValueError("Agent metric contains unexpected fields.")
            if not isinstance(item["agent_id"], str) or item["agent_id"] not in self.agent_ids:
                raise ValueError("Agent metric identifier is not recognized.")
            agent_latency = item["latency_ms"]
            if isinstance(agent_latency, bool) or not isinstance(agent_latency, int) or agent_latency < 0:
                raise ValueError("Agent latency must be a non-negative integer.")
            safe_agents.append({
                "agent_id": item["agent_id"],
                "latency_ms": agent_latency,
                "input_tokens": self._optional_count(item["input_tokens"], "agent input tokens"),
                "output_tokens": self._optional_count(item["output_tokens"], "agent output tokens"),
            })
        return {
            "run_id": record["run_id"],
            "workflow_id": record["workflow_id"],
            "created_at": timestamp.astimezone(timezone.utc).isoformat(),
            "total_latency_ms": latency,
            "token_usage": token_usage,
            "estimated_cost_usd": round(float(cost), 8) if cost is not None else None,
            "guardrail_status": record["guardrail_status"],
            "revision_passes": revision_passes,
            "agents": safe_agents,
        }

    def save_metrics(self, record: dict[str, Any]) -> None:
        safe_record = self._sanitize_metrics(record)
        if self.production and (self.redis is None or self.cipher is None):
            raise StoreConfigurationError("Encrypted shared metric storage is unavailable.")
        created_at = datetime.fromisoformat(safe_record["created_at"].replace("Z", "+00:00"))
        if self.redis is not None:
            pipeline = self.redis.pipeline(transaction=True)
            pipeline.set(
                f"crewcommerce:metrics:{safe_record['run_id']}",
                self._encode(safe_record),
                ex=self.retention_seconds,
            )
            pipeline.zadd(
                "crewcommerce:metrics:index",
                {safe_record["run_id"]: created_at.timestamp()},
            )
            pipeline.zremrangebyscore(
                "crewcommerce:metrics:index",
                "-inf",
                time.time() - self.retention_seconds,
            )
            pipeline.expire("crewcommerce:metrics:index", self.retention_seconds)
            pipeline.execute()
            return

        with self._file_lock:
            records = self._read_local_metrics()
            records.insert(0, safe_record)
            self.metrics_path.parent.mkdir(parents=True, exist_ok=True)
            handle, temporary_path = tempfile.mkstemp(
                prefix="metrics-",
                suffix=".json",
                dir=self.metrics_path.parent,
            )
            try:
                with os.fdopen(handle, "w", encoding="utf-8") as file:
                    json.dump(records[: self.max_metric_records], file, ensure_ascii=False, indent=2)
                os.replace(temporary_path, self.metrics_path)
            finally:
                if os.path.exists(temporary_path):
                    os.unlink(temporary_path)

    def _read_local_metrics(self) -> list[dict[str, Any]]:
        if not self.metrics_path.exists():
            return []
        with self.metrics_path.open(encoding="utf-8") as file:
            records = json.load(file)
        if not isinstance(records, list) or any(not isinstance(item, dict) for item in records):
            raise ValueError("Metric history must be a list of objects.")
        return [self._sanitize_metrics(item) for item in records]

    def recent_metrics(
        self,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        start_at = start or datetime.now(timezone.utc) - timedelta(days=30)
        end_at = end or datetime.now(timezone.utc)
        if self.redis is None:
            records = self._read_local_metrics()
        else:
            run_ids = self.redis.zrevrangebyscore(
                "crewcommerce:metrics:index",
                end_at.timestamp(),
                start_at.timestamp(),
                start=0,
                num=limit,
            )
            records = []
            for run_id in run_ids:
                value = self.redis.get(f"crewcommerce:metrics:{run_id}")
                if value is not None:
                    records.append(self._decode(value))
        in_range = [
            record
            for record in records
            if start_at
            <= datetime.fromisoformat(record["created_at"].replace("Z", "+00:00"))
            <= end_at
        ]
        return sorted(in_range, key=lambda record: record["created_at"], reverse=True)[:limit]

    def remaining_daily_runs(self, now: float | None = None) -> int:
        moment = time.time() if now is None else now
        day_bucket = int(moment // 86400)
        key = f"crewcommerce:quota:global:day:{day_bucket}"
        if self.redis is not None:
            count = int(self.redis.get(key) or 0)
        else:
            with self._counter_lock:
                count, expires_at = self._local_counts.get(key, (0, 0.0))
                if expires_at <= moment:
                    count = 0
        return max(0, self.global_daily_limit - count)

    def consume_run_quota(self, ip_digest: str, now: float | None = None) -> tuple[str | None, int]:
        moment = time.time() if now is None else now
        hour_bucket = int(moment // 3600)
        day_bucket = int(moment // 86400)
        ip_key = f"crewcommerce:quota:ip:{ip_digest}:{hour_bucket}"
        hour_key = f"crewcommerce:quota:global:hour:{hour_bucket}"
        day_key = f"crewcommerce:quota:global:day:{day_bucket}"
        limits = (
            ("per_ip_hour", ip_key, self.per_ip_hourly_limit, 3600 - int(moment % 3600)),
            ("global_hour", hour_key, self.global_hourly_limit, 3600 - int(moment % 3600)),
            ("global_day", day_key, self.global_daily_limit, 86400 - int(moment % 86400)),
        )

        if self.redis is not None:
            script = """
            local values = {}
            for i = 1, #KEYS do
              local count = redis.call('INCR', KEYS[i])
              if count == 1 then redis.call('EXPIRE', KEYS[i], ARGV[i]) end
              values[i] = count
            end
            return values
            """
            counts = self.redis.eval(
                script,
                len(limits),
                *(item[1] for item in limits),
                *(item[3] for item in limits),
            )
        else:
            counts = []
            with self._counter_lock:
                for _, key, _, seconds in limits:
                    count, expires_at = self._local_counts.get(key, (0, 0.0))
                    if expires_at <= moment:
                        count = 0
                    count += 1
                    self._local_counts[key] = (count, moment + seconds)
                    counts.append(count)

        for (name, _, limit, seconds), count in zip(limits, counts):
            if int(count) > limit:
                return name, seconds
        return None, 0

    def claim_digest(self, day_key: str) -> bool:
        key = f"crewcommerce:digest:{day_key}"
        if self.redis is not None:
            return bool(self.redis.set(key, "sending", nx=True, ex=10 * 60))
        with self._digest_lock:
            if day_key in self._local_digest_claims:
                return False
            self._local_digest_claims.add(day_key)
            return True

    def complete_digest(self, day_key: str) -> None:
        key = f"crewcommerce:digest:{day_key}"
        if self.redis is not None:
            self.redis.set(key, "sent", ex=36 * 60 * 60)

    def release_digest(self, day_key: str) -> None:
        key = f"crewcommerce:digest:{day_key}"
        if self.redis is not None:
            self.redis.delete(key)
            return
        with self._digest_lock:
            self._local_digest_claims.discard(day_key)
