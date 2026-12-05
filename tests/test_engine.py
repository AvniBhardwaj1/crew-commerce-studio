import os
import threading
import unittest
from unittest.mock import patch

import engine
import orchestration
from engine import AgentStructuredOutput
from guardrails import benchmark_summary, evaluate_guardrails


class WorkflowExecutionTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "workflow": "competitors",
            "product_name": "Studio Earbuds",
            "context": "Brand X has a model in the same category.",
        }

    def test_missing_key_raises_configuration_error_without_running_crew(self):
        with patch.dict(os.environ, {"LLM_API_KEY": ""}), patch.object(engine, "_run_crewai") as crew_call:
            with self.assertRaisesRegex(engine.WorkflowConfigurationError, "LLM_API_KEY is not set"):
                engine.run_workflow(self.payload)
        crew_call.assert_not_called()

    def test_configured_key_calls_live_crew(self):
        outputs = [{"agent": "Mocked Crew", "title": "Analysis", "content": "Generated output."}]
        with patch.dict(os.environ, {"LLM_API_KEY": "test-key"}), patch.object(
            engine, "_run_crewai", return_value=outputs
        ) as crew_call:
            result = engine.run_workflow(self.payload)

        self.assertEqual(result, (outputs, "crewai"))
        crew_call.assert_called_once_with(self.payload)

    def test_missing_provider_sdk_returns_configuration_error(self):
        with patch.dict(os.environ, {"LLM_API_KEY": "test-key"}), patch(
            "crewai.LLM", side_effect=ImportError("optional provider SDK unavailable")
        ):
            with self.assertRaisesRegex(
                engine.WorkflowConfigurationError,
                "configured LLM provider SDK is unavailable",
            ):
                engine._run_crewai(self.payload)

    def test_workflows_define_distinct_task_output_contracts(self):
        for workflow in engine.WORKFLOWS.values():
            self.assertEqual(len(workflow["agents"]), len(workflow["expected_outputs"]))
            self.assertEqual(len(workflow["agents"]), len(set(workflow["expected_outputs"])))
        launch_outputs = engine.WORKFLOWS["product_launch"]["expected_outputs"]
        self.assertIn("Market Snapshot", launch_outputs[0])
        self.assertIn("Product Title", launch_outputs[1])
        self.assertIn("Flagged Claims to Verify", launch_outputs[2])

    def test_workflow_catalog_exposes_real_agent_sequence(self):
        workflows = engine.get_workflows()
        self.assertEqual(len(workflows), 5)
        launch = next(item for item in workflows if item["id"] == "product_launch")
        self.assertEqual([agent["id"] for agent in launch["agent_sequence"]], [
            "market_researcher", "copywriter", "editor",
        ])
        self.assertEqual(launch["agent_sequence"][0]["name"], "Mira")

    def test_guardrail_benchmark_detects_unsupported_specs(self):
        self.assertEqual(benchmark_summary()["status"], "pass")
        result = evaluate_guardrails(
            "Wireless earbuds. Wireless case charging.",
            ["Wireless earbuds offer 52 hours of battery."],
        )
        self.assertEqual(result["status"], "review")
        self.assertFalse(result["checks"]["unsupported_specifications"])

    def test_editor_revision_is_limited_to_one_copywriter_pass(self):
        agent_metrics = [{
            "agent_id": "copywriter",
            "name": "Eli",
            "role": "Product Copywriter",
            "latency_ms": 40,
            "input_tokens": 10,
            "output_tokens": 8,
        }]
        telemetry = {
            "total_latency_ms": 60,
            "token_usage": {"input_tokens": 20, "output_tokens": 12, "total_tokens": 32},
            "estimated_cost_usd": None,
            "agents": agent_metrics,
            "guardrail_check": {"status": "review", "issues": ["Unsupported specification: 52 hours"]},
            "revision_passes": 0,
        }
        execution = {
            "outputs": [
                {"agent_id": "market_researcher", "content": "Market notes."},
                {"agent_id": "copywriter", "content": "Original product copy."},
                {"agent_id": "editor", "content": "Verify Brand Y's leaked claim."},
            ],
            "telemetry": telemetry,
            "revision_required": True,
            "revision_instructions": ["Remove the unverified 52-hour battery claim."],
            "context": "Product brief",
            "llm": object(),
            "agent_prompts": {"copywriter": {}},
        }
        revision_metrics = {
            "total_latency_ms": 15,
            "token_usage": {"input_tokens": 5, "output_tokens": 4, "total_tokens": 9},
            "estimated_cost_usd": None,
            "agents": [{
                "agent_id": "copywriter",
                "name": "Eli",
                "role": "Product Copywriter",
                "latency_ms": 15,
                "input_tokens": 5,
                "output_tokens": 4,
            }],
        }
        payload = {
            "workflow": "product_launch",
            "product_name": "Wireless earbuds",
            "context": "Charging case, wireless charging, no battery-life claim.",
        }
        with patch.object(orchestration, "run_crew", return_value=execution), patch.object(
            orchestration,
            "run_copywriter_revision",
            return_value=(AgentStructuredOutput(content="Revised, evidence-grounded copy."), revision_metrics),
        ) as rewrite:
            result = orchestration.execute_workflow_flow(
                payload,
                "test-run",
                lambda _: None,
                threading.Event(),
            )

        rewrite.assert_called_once()
        self.assertEqual(result.outputs[1]["content"], "Revised, evidence-grounded copy.")
        self.assertEqual(result.telemetry["revision_passes"], 1)
        self.assertEqual(result.telemetry["total_latency_ms"], 75)
        self.assertEqual(result.telemetry["token_usage"]["total_tokens"], 41)

    def test_flow_does_not_rewrite_when_editor_does_not_flag_claims(self):
        execution = {
            "outputs": [
                {"agent_id": "market_researcher", "content": "Market notes."},
                {"agent_id": "copywriter", "content": "Original product copy."},
                {"agent_id": "editor", "content": "No unsupported claims found."},
            ],
            "telemetry": {
                "total_latency_ms": 20,
                "token_usage": {"input_tokens": None, "output_tokens": None, "total_tokens": None},
                "estimated_cost_usd": None,
                "agents": [],
                "guardrail_check": {"status": "pass", "issues": []},
                "revision_passes": 0,
            },
            "revision_required": False,
            "revision_instructions": [],
            "context": "Product brief",
            "llm": object(),
            "agent_prompts": {"copywriter": {}},
        }
        payload = {
            "workflow": "product_launch",
            "product_name": "Wireless earbuds",
            "context": "Charging case, wireless charging.",
        }
        with patch.object(orchestration, "run_crew", return_value=execution), patch.object(
            orchestration, "run_copywriter_revision"
        ) as rewrite:
            result = orchestration.execute_workflow_flow(
                payload,
                "test-run",
                lambda _: None,
                threading.Event(),
            )
        rewrite.assert_not_called()
        self.assertEqual(result.telemetry["revision_passes"], 0)


if __name__ == "__main__":
    unittest.main()
