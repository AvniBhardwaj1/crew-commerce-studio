from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from threading import RLock
from typing import Any, Literal

from crewai.flow import Flow, listen, persist, router, start
from crewai.flow.persistence.base import FlowPersistence
from pydantic import BaseModel, PrivateAttr

from engine import (
    WORKFLOWS,
    merge_revision_telemetry,
    run_copywriter_revision,
    run_crew,
    WorkflowCancelled,
)
from guardrails import evaluate_guardrails, trusted_source


class WorkflowFlowState(BaseModel):
    run_id: str
    phase: str = "queued"
    revision_requested: bool = False
    revision_passes: int = 0


class EphemeralFlowPersistence(FlowPersistence):
    persistence_type: str = "EphemeralFlowPersistence"
    _states: OrderedDict[str, dict[str, Any]] = PrivateAttr(default_factory=OrderedDict)
    _lock: RLock = PrivateAttr(default_factory=RLock)
    _max_states: int = PrivateAttr(default=128)

    def init_db(self) -> None:
        return

    def save_state(
        self,
        flow_uuid: str,
        method_name: str,
        state_data: dict[str, Any] | BaseModel,
    ) -> None:
        if isinstance(state_data, BaseModel):
            source = state_data.model_dump(mode="json")
        else:
            source = dict(state_data)
        safe_state = {
            key: source[key]
            for key in ("id", "run_id", "phase", "revision_requested", "revision_passes")
            if key in source
        }
        with self._lock:
            self._states[flow_uuid] = safe_state
            self._states.move_to_end(flow_uuid)
            while len(self._states) > self._max_states:
                self._states.popitem(last=False)

    def load_state(self, flow_uuid: str) -> dict[str, Any] | None:
        with self._lock:
            state = self._states.get(flow_uuid)
            return deepcopy(state) if state is not None else None

    def forget(self, flow_uuid: str) -> None:
        with self._lock:
            self._states.pop(flow_uuid, None)


_FLOW_PERSISTENCE = EphemeralFlowPersistence()


@dataclass
class WorkflowFlowResult:
    outputs: list[dict[str, Any]]
    telemetry: dict[str, Any]


@persist(_FLOW_PERSISTENCE)
class CrewCommerceFlow(Flow[WorkflowFlowState]):
    _payload: dict[str, Any] = PrivateAttr(default_factory=dict)
    _emit: Callable[[dict[str, Any]], None] = PrivateAttr()
    _cancelled: Any = PrivateAttr()
    _execution: dict[str, Any] | None = PrivateAttr(default=None)

    def configure(
        self,
        payload: dict[str, Any],
        emit: Callable[[dict[str, Any]], None],
        cancelled: Any,
    ) -> None:
        self._payload = payload
        self._emit = emit
        self._cancelled = cancelled

    @start()
    def analyze_and_review(self) -> None:
        self.state.phase = "running"
        self._execution = run_crew(self._payload, self._emit, self._cancelled)
        workflow = WORKFLOWS[self._payload["workflow"]]
        supports_revision = "copywriter" in workflow["agents"] and "editor" in workflow["agents"]
        self.state.revision_requested = bool(
            supports_revision and self._execution["revision_required"]
        )

    @router(analyze_and_review, emit=["rewrite", "finish"])
    def route_review(self) -> Literal["rewrite", "finish"]:
        if self.state.revision_requested and self.state.revision_passes == 0:
            self._emit({
                "type": "revision_requested",
                "message": "Editor identified a specific claim for one targeted rewrite.",
            })
            return "rewrite"
        return "finish"

    @listen("rewrite")
    def rewrite_copy(self) -> None:
        if self._cancelled.is_set():
            raise WorkflowCancelled("The visitor cancelled the workflow.")
        if self._execution is None:
            raise RuntimeError("The workflow review state is unavailable.")
        workflow = WORKFLOWS[self._payload["workflow"]]
        writer_index = workflow["agents"].index("copywriter")
        self.state.phase = "revision"
        self._emit({
            "type": "revision_started",
            "agent_id": "copywriter",
            "agent": "Eli",
            "message": "Copywriter is making one targeted revision.",
        })
        revised, revision_metrics = run_copywriter_revision(
            self._payload,
            self._execution["context"],
            self._execution["outputs"][writer_index]["content"],
            self._execution["revision_instructions"],
            self._execution["llm"],
            self._execution["agent_prompts"],
            self._emit,
            self._cancelled,
        )
        self._execution["outputs"][writer_index]["content"] = revised.content.strip()
        self._execution["telemetry"] = merge_revision_telemetry(
            self._execution["telemetry"],
            revision_metrics,
        )
        guardrail_check = evaluate_guardrails(
            trusted_source(self._payload),
            [output["content"] for output in self._execution["outputs"]],
        )
        self._execution["telemetry"]["guardrail_check"] = guardrail_check
        self.state.revision_passes = 1
        self._execution["telemetry"]["revision_passes"] = 1
        self._emit({
            "type": "revision_completed",
            "agent_id": "copywriter",
            "agent": "Eli",
            "metrics": next(
                item for item in self._execution["telemetry"]["agents"]
                if item["agent_id"] == "copywriter"
            ),
        })

    @router(rewrite_copy, emit=["finish"])
    def finish_after_revision(self) -> Literal["finish"]:
        return "finish"

    @listen("finish")
    def complete(self) -> None:
        if self._execution is None:
            raise RuntimeError("The workflow did not produce an execution result.")
        self.state.phase = "complete"
        self._emit({
            "type": "rendering_final_brief",
            "message": "Guardrail checks complete; assembling the final brief.",
        })


def execute_workflow_flow(
    payload: dict[str, Any],
    run_id: str,
    emit: Callable[[dict[str, Any]], None],
    cancelled: Any,
) -> WorkflowFlowResult:
    flow = CrewCommerceFlow(initial_state=WorkflowFlowState(run_id=run_id))
    flow.configure(payload, emit, cancelled)
    try:
        flow.kickoff()
        if flow._execution is None:
            raise RuntimeError("The workflow completed without a result.")
        return WorkflowFlowResult(
            outputs=flow._execution["outputs"],
            telemetry=flow._execution["telemetry"],
        )
    finally:
        state_id = str(getattr(flow.state, "id", ""))
        if state_id:
            _FLOW_PERSISTENCE.forget(state_id)
