import json
import os
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["ENVIRONMENT"] = "test"
os.environ["REDIS_URL"] = ""
os.environ["DATA_ENCRYPTION_KEY"] = ""

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

import digest
import email_service
import main
from email_service import DigestAlreadySent
from markdown_utils import render_markdown
from orchestration import WorkflowFlowResult
from storage import RunStore


class CrewCommerceApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.metrics_path = Path(self.temp_dir.name) / "run_metrics.json"
        self.store = RunStore(self.metrics_path)
        self.store_patch = patch.object(main, "store", self.store)
        self.store_patch.start()
        self.api_key_patch = patch.dict(os.environ, {"LLM_API_KEY": ""})
        self.api_key_patch.start()
        self.client = TestClient(main.app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.api_key_patch.stop()
        self.store_patch.stop()
        self.temp_dir.cleanup()

    def payload(self):
        return {
            "workflow": "competitors",
            "product_name": "Studio Earbuds",
            "context": "Brand X has a model in the same category.",
        }

    @staticmethod
    def fake_execution(payload, run_id, emit, cancelled):
        agent_metrics = {
            "agent_id": "competitor_analyst",
            "name": "Mira",
            "role": "Market Research Analyst",
            "latency_ms": 27,
            "input_tokens": 13,
            "output_tokens": 8,
        }
        emit({
            "type": "agent_started",
            "agent_id": "competitor_analyst",
            "agent": "Mira",
            "role": agent_metrics["role"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        emit({
            "type": "agent_token",
            "agent_id": "competitor_analyst",
            "text": "**Brand X** has a market presence.",
        })
        emit({
            "type": "agent_completed",
            "agent_id": "competitor_analyst",
            "agent": "Mira",
            "metrics": agent_metrics,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        return WorkflowFlowResult(
            outputs=[{
                "agent_id": "competitor_analyst",
                "agent": "Market Research Analyst",
                "name": "Mira",
                "title": "Competitive readout",
                "content": "**Specific finding**\n\n<script>alert(1)</script>",
            }],
            telemetry={
                "total_latency_ms": 27,
                "token_usage": {"input_tokens": 13, "output_tokens": 8, "total_tokens": 21},
                "estimated_cost_usd": None,
                "agents": [agent_metrics],
                "guardrail_check": {
                    "status": "pass",
                    "issues": [],
                    "checks": {"unsupported_specifications": True, "policy_leak": True},
                },
                "revision_passes": 0,
            },
        )

    def test_health_reports_required_configuration(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["mode"], "unconfigured")
        self.assertEqual(response.json()["configuration_error"], "LLM_API_KEY is not set")
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertIn("frame-ancestors 'none'", response.headers["content-security-policy"])

    def test_dashboard_uses_real_catalog_and_quota_not_sample_kpis(self):
        response = self.client.get("/api/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["workflow_count"], 5)
        self.assertEqual(response.json()["agent_count"], 6)
        self.assertEqual(response.json()["daily_quota"]["remaining"], self.store.global_daily_limit)
        self.assertNotIn("activity", response.json())
        self.assertNotIn("metrics", response.json())

    def test_catalog_lists_five_workflows_and_six_agents(self):
        response = self.client.get("/api/workflows")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["workflows"]), 5)
        self.assertEqual(len(response.json()["agents"]), 6)
        self.assertTrue(response.json()["workflows"][0]["agent_sequence"])

    def test_missing_key_returns_configuration_error_without_running_flow(self):
        response = self.client.post("/api/runs/stream", json=self.payload())
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "LLM_API_KEY is not set")
        self.assertFalse(self.metrics_path.exists())

    def test_sse_stream_contains_agent_lifecycle_and_sanitized_final_result(self):
        with patch.dict(os.environ, {"LLM_API_KEY": "test-key"}), patch.object(
            main, "execute_workflow_flow", side_effect=self.fake_execution
        ) as flow_call:
            response = self.client.post("/api/runs/stream", json=self.payload())

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response.headers["content-type"])
        self.assertIn("event: agent_started", response.text)
        self.assertIn("event: agent_token", response.text)
        self.assertIn("event: agent_completed", response.text)
        self.assertIn("event: run_complete", response.text)
        run_complete = next(
            json.loads(line.removeprefix("data: "))
            for line in response.text.splitlines()
            if line.startswith("data: ") and '"type":"run_complete"' in line
        )
        record = run_complete["record"]
        self.assertEqual(record["mode"], "crewai")
        self.assertEqual(record["outputs"][0]["content"], "**Specific finding**\n\n<script>alert(1)</script>")
        self.assertIn("<strong>Specific finding</strong>", record["outputs"][0]["content_html"])
        self.assertNotIn("<script>", record["outputs"][0]["content_html"])
        self.assertEqual(len(self.store.recent_metrics()), 1)
        metric_text = self.metrics_path.read_text(encoding="utf-8")
        self.assertNotIn("Studio Earbuds", metric_text)
        self.assertNotIn("Specific finding", metric_text)
        self.assertNotIn("Brand X", metric_text)
        flow_call.assert_called_once()

    def test_public_server_run_history_routes_do_not_exist(self):
        self.assertEqual(self.client.get("/api/runs").status_code, 404)
        self.assertEqual(self.client.get("/api/runs/some-id").status_code, 404)

    def test_extra_fields_and_oversized_requests_are_rejected(self):
        extra_field = self.client.post(
            "/api/runs/stream",
            json={**self.payload(), "admin": True},
        )
        self.assertEqual(extra_field.status_code, 422)
        large_body = b'{"workflow":"reviews","product_name":"test","context":"' + b"x" * 8200 + b'"}'
        oversized = self.client.post(
            "/api/runs/stream",
            content=large_body,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(oversized.status_code, 413)

    def test_per_ip_workflow_limit_blocks_fourth_run(self):
        with patch.dict(os.environ, {"LLM_API_KEY": "test-key"}), patch.object(
            main,
            "execute_workflow_flow",
            side_effect=self.fake_execution,
        ) as flow_call:
            responses = [self.client.post("/api/runs/stream", json=self.payload()) for _ in range(4)]

        self.assertEqual([response.status_code for response in responses], [200, 200, 200, 429])
        self.assertGreaterEqual(int(responses[3].headers["retry-after"]), 1)
        self.assertLessEqual(int(responses[3].headers["retry-after"]), 3600)
        self.assertEqual(flow_call.call_count, 3)

    def test_digest_endpoint_requires_bearer_and_rejects_recipient_input(self):
        configured = replace(main.settings, cron_secret="t" * 40)
        with patch.object(main, "settings", configured), patch.object(main, "send_morning_digest") as send:
            unauthorized = self.client.post("/api/admin/send-digest", json={})
            arbitrary_recipient = self.client.post(
                "/api/admin/send-digest",
                headers={"Authorization": f"Bearer {configured.cron_secret}"},
                json={"recipient": "visitor@example.com"},
            )
            send.return_value = {"status": "sent", "run_count": 0, "date": "2026-01-01"}
            authorized = self.client.post(
                "/api/admin/send-digest",
                headers={"Authorization": f"Bearer {configured.cron_secret}"},
                json={},
            )

        self.assertEqual(unauthorized.status_code, 401)
        self.assertEqual(arbitrary_recipient.status_code, 422)
        self.assertEqual(authorized.status_code, 200)
        send.assert_called_once()

    def test_digest_status_never_reveals_configured_recipient_or_key(self):
        configured = replace(main.settings, cron_secret="t" * 40)
        with patch.object(main, "settings", configured), patch.dict(os.environ, {
            "EMAIL_PROVIDER": "resend",
            "EMAIL_API_KEY": "test-provider-key",
            "EMAIL_FROM": "studio@example.com",
            "DIGEST_RECIPIENT_EMAIL": "owner@example.com",
        }):
            response = self.client.get("/api/digest/status")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("owner@example.com", response.text)
        self.assertNotIn("test-provider-key", response.text)
        self.assertTrue(response.json()["enabled"])

    def test_digest_is_idempotent_and_contains_only_aggregate_data(self):
        moment = datetime(2026, 1, 1, 3, 0, tzinfo=timezone.utc)
        record = {
            "run_id": "digest-test",
            "workflow_id": "competitors",
            "created_at": moment.isoformat(),
            "total_latency_ms": 120,
            "token_usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
            "estimated_cost_usd": 0.0001,
            "guardrail_status": "pass",
            "revision_passes": 0,
            "agents": [],
        }
        self.store.save_metrics(record)
        with patch.dict(os.environ, {
            "EMAIL_PROVIDER": "resend",
            "EMAIL_API_KEY": "test-provider-key",
            "EMAIL_FROM": "studio@example.com",
            "DIGEST_RECIPIENT_EMAIL": "owner@example.com",
        }), patch.object(digest, "send_digest_email") as send:
            result = digest.send_morning_digest(self.store, moment)
            with self.assertRaises(DigestAlreadySent):
                digest.send_morning_digest(self.store, moment)

        self.assertEqual(result["status"], "sent")
        self.assertEqual(result["run_count"], 1)
        self.assertEqual(send.call_count, 1)
        self.assertNotIn("Studio Earbuds", send.call_args.args[1])
        self.assertNotIn("Brand X", send.call_args.args[1])

    def test_email_provider_uses_only_server_configured_recipient(self):
        with patch.dict(os.environ, {
            "EMAIL_PROVIDER": "resend",
            "EMAIL_API_KEY": "test-provider-key",
            "EMAIL_FROM": "studio@example.com",
            "DIGEST_RECIPIENT_EMAIL": "owner@example.com",
        }), patch.object(email_service, "_send_rest") as send:
            email_service.send_digest_email("Digest", "Summary", "<p>Summary</p>")

        payload = send.call_args.args[2]
        self.assertEqual(payload["to"], ["owner@example.com"])

    def test_markdown_renderer_disables_raw_html_and_keeps_formatting(self):
        rendered = render_markdown("<img src=x onerror=alert(1)>\n\n**bold**")
        self.assertNotIn("<img", rendered)
        self.assertIn("<strong>bold</strong>", rendered)

    def test_global_hourly_and_daily_quotas_are_enforced(self):
        hourly = RunStore(Path(self.temp_dir.name) / "quota-hourly.json")
        now = 1_767_225_600.0
        for index in range(hourly.global_hourly_limit):
            name, _ = hourly.consume_run_quota(f"visitor-{index}", now)
            self.assertIsNone(name)
        name, _ = hourly.consume_run_quota("visitor-extra", now)
        self.assertEqual(name, "global_hour")

        daily = RunStore(Path(self.temp_dir.name) / "quota-daily.json")
        for index in range(daily.global_daily_limit):
            now = 1_767_225_600.0 + (index // 14) * 3600
            name, _ = daily.consume_run_quota(f"daily-visitor-{index}", now)
            self.assertIsNone(name)
        name, _ = daily.consume_run_quota("daily-visitor-extra", 1_767_225_600.0 + 2 * 3600)
        self.assertEqual(name, "global_day")

    def test_metric_schema_rejects_visitor_content(self):
        record = {
            "run_id": "private",
            "workflow_id": "competitors",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "total_latency_ms": 0,
            "token_usage": {"input_tokens": None, "output_tokens": None, "total_tokens": None},
            "estimated_cost_usd": None,
            "guardrail_status": "pass",
            "revision_passes": 0,
            "agents": [],
            "product_name": "private product",
        }
        with self.assertRaisesRegex(ValueError, "unexpected or missing fields"):
            self.store.save_metrics(record)
        self.assertFalse(self.metrics_path.exists())

    def test_production_redis_metric_records_are_encrypted(self):
        key = Fernet.generate_key().decode("ascii")
        fake_redis = unittest.mock.MagicMock()
        encrypted_store = RunStore(
            Path(self.temp_dir.name) / "unused.json",
            production=True,
            redis_url="rediss://redis.example",
            encryption_key=key,
        )
        record = {
            "run_id": "safe-test-id",
            "workflow_id": "competitors",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "total_latency_ms": 22,
            "token_usage": {"input_tokens": 5, "output_tokens": 7, "total_tokens": 12},
            "estimated_cost_usd": None,
            "guardrail_status": "pass",
            "revision_passes": 0,
            "agents": [],
        }
        with patch("redis.Redis.from_url", return_value=fake_redis):
            encrypted_store.initialize()
            encrypted_store.save_metrics(record)
        encrypted_value = fake_redis.pipeline.return_value.set.call_args.args[1]
        self.assertNotIn("safe-test-id", encrypted_value)
        self.assertEqual(encrypted_store._decode(encrypted_value), record)
        encrypted_store.close()


if __name__ == "__main__":
    unittest.main()
