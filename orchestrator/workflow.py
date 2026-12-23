"""Eight-stage bounded incident-response workflow owned by Role 2."""

import json
import os
from copy import deepcopy
from typing import Any, Dict, List, Optional

import httpx

from rag.engine import query_knowledge_base
from shared.config import DATA_DIR, MAX_VERIFY_LOOPS
from shared.schema import A2ATaskRequest, AlertPayload, IncidentState, ProposedAction
from orchestrator.a2a_client import A2AClient
from orchestrator.mcp_client import MCPClient
from orchestrator.postmortem import render_postmortem

STAGES = ["triage", "gather_evidence", "form_hypothesis", "verify_hypothesis", "propose_fix", "human_approval", "execute_fix", "draft_postmortem"]


class IncidentWorkflow:
    def __init__(self, mcp_client: Optional[MCPClient] = None, a2a_client: Optional[A2AClient] = None) -> None:
        self.mcp, self.a2a = mcp_client or MCPClient(), a2a_client or A2AClient()
        self.trace: List[Dict[str, Any]] = []
        self._pending: Dict[str, IncidentState] = {}

    def _record(self, stage: str, detail: str) -> None:
        self.trace.append({"stage": stage, "detail": detail})

    @staticmethod
    def load_alert(incident_id: str) -> AlertPayload:
        with open(os.path.join(DATA_DIR, "seeded_incidents.json"), encoding="utf-8") as handle:
            match = next((x for x in json.load(handle) if x["incident_id"] == incident_id), None)
        if not match:
            raise KeyError(f"Unknown incident_id={incident_id}")
        return AlertPayload(**{k: v for k, v in match.items() if k in AlertPayload.model_fields})

    def triage(self, state: IncidentState) -> None:
        text = f"{state.alert.title} {state.alert.symptom_summary}".lower()
        if state.alert.severity == "INFO" or "cleared automatically" in text:
            category = "benign"
        elif any(x in text for x in ("db ", "database", "deadlock", "pool", "sql")):
            category = "db_slow"
        elif any(x in text for x in ("deploy", "release", "rollout", "oomkilled", "crashloop")):
            category = "deploy_regression"
        elif "upstream" in text or "timeout" in text:
            category = "upstream_timeout"
        elif any(x in text for x in ("cpu", "memory", "resource")):
            category = "resource_spike"
        else:
            category = "unknown"
        state.triage_category = category
        self._record("triage", f"Classified as {category}")

    def gather_evidence(self, state: IncidentState) -> None:
        state.metrics, state.logs = self.mcp.gather_observability(state.alert.incident_id)
        state.deploys = self.mcp.deployments(state.alert.service)
        symptom = state.alert.symptom_summary + " " + " ".join(x.message for x in state.logs)
        state.rag_response = query_knowledge_base(state.alert.service, state.alert.version, symptom)
        if state.triage_category == "db_slow":
            try:
                state.db_specialist_report = self.a2a.diagnose(A2ATaskRequest(task_id=f"A2A-{state.alert.incident_id}", service=state.alert.service, version=state.alert.version, symptom=symptom, db_pool_active=state.metrics.db_pool_active, p95_latency_ms=state.metrics.p95_latency_ms))
            except (httpx.HTTPError, ValueError):
                state.db_specialist_report = None
        self._record("gather_evidence", "Collected MCP telemetry/deploys, RAG, and conditional A2A evidence")

    def form_hypothesis(self, state: IncidentState) -> None:
        if state.db_specialist_report:
            state.hypothesis = state.db_specialist_report.findings_summary
        elif state.rag_response and not state.rag_response.abstained:
            state.hypothesis = state.rag_response.summary
        elif state.triage_category == "benign":
            state.hypothesis = "Transient condition cleared; current telemetry is within baseline."
        else:
            state.hypothesis = "Root cause inconclusive with current telemetry."
        self._record("form_hypothesis", state.hypothesis)

    def verify_hypothesis(self, state: IncidentState) -> bool:
        signals = sum((bool(state.logs), bool(state.deploys), bool(state.db_specialist_report), bool(state.rag_response and not state.rag_response.abstained)))
        verified = signals >= 2 or state.triage_category == "benign"
        state.confidence = min(0.95, 0.25 + signals * 0.2) if verified else 0.25
        self._record("verify_hypothesis", f"{signals} independent signals; verified={verified}")
        return verified

    def propose_fix(self, state: IncidentState) -> None:
        if state.triage_category == "deploy_regression" and state.deploys:
            active = next((x for x in state.deploys if x.status == "ACTIVE"), state.deploys[0])
            action = ProposedAction(tool="rollback", service=state.alert.service, target_version=active.previous_version, rationale="Recent active deployment corroborates the regression.", requires_human_approval=True)
        elif state.triage_category == "db_slow":
            action = ProposedAction(tool="db_index_remediation", service=state.alert.service, rationale="DB evidence requires reviewed index/locking remediation.", requires_human_approval=True)
        elif state.triage_category == "upstream_timeout":
            action = ProposedAction(tool="circuit_breaker", service=state.alert.service, rationale="Stable deploy history indicates an upstream dependency failure.", requires_human_approval=True)
        else:
            action = ProposedAction(tool="no_op", service=state.alert.service, rationale="Safe closure or insufficient grounded evidence.", requires_human_approval=False)
        state.proposed_action = action
        self._record("propose_fix", f"Proposed {action.tool}")

    def execute_fix(self, state: IncidentState) -> None:
        action = state.proposed_action
        if not action or action.tool == "no_op":
            state.execution_result = {"status": "no_action"}
        elif action.tool == "rollback":
            state.execution_result = self.mcp.execute_rollback(service=action.service, target_version=action.target_version or "", incident_id=state.alert.incident_id, approved_by=state.approved_by or "", reason=action.rationale)
        else:
            state.execution_result = {"status": "recommended", "action": action.tool, "note": "Requires execution by the owning specialist/control plane."}
        self._record("execute_fix", state.execution_result.get("status", "unknown"))

    def run_diagnosis(self, incident_id: str) -> IncidentState:
        self.trace = []
        state = IncidentState(alert=self.load_alert(incident_id))
        self.triage(state)
        self.gather_evidence(state)
        self.form_hypothesis(state)
        while not self.verify_hypothesis(state) and state.loop_count < MAX_VERIFY_LOOPS:
            state.loop_count += 1
            self.gather_evidence(state)
            self.form_hypothesis(state)
        if state.confidence < 0.5:
            state.hypothesis = "Root cause inconclusive with current telemetry."
        self.propose_fix(state)
        if state.proposed_action and state.proposed_action.tool == "rollback":
            self._record("human_approval", "Paused pending a named human approver")
            state.execution_result = {"status": "PENDING_APPROVAL", "trace": deepcopy(self.trace)}
            self._pending[incident_id] = deepcopy(state)
            return state
        self._record("human_approval", "No automatic privileged write requested")
        self.execute_fix(state)
        state.postmortem_md = render_postmortem(state)
        self._record("draft_postmortem", "Generated grounded Markdown postmortem")
        state.execution_result["trace"] = deepcopy(self.trace)
        return state

    def approve_and_execute(self, incident_id: str, approver: str) -> IncidentState:
        name = approver.strip()
        if not name:
            raise ValueError("A named human approver is required")
        if incident_id not in self._pending:
            raise KeyError(f"No pending approval for incident_id={incident_id}")
        state = deepcopy(self._pending.pop(incident_id))
        state.approved_by = name
        self._record("human_approval", f"Approved by {name}")
        self.execute_fix(state)
        state.postmortem_md = render_postmortem(state)
        self._record("draft_postmortem", "Generated grounded Markdown postmortem")
        state.execution_result["trace"] = deepcopy(self.trace)
        return state


_DEFAULT_WORKFLOW = IncidentWorkflow()


def run_diagnosis(incident_id: str) -> IncidentState:
    return _DEFAULT_WORKFLOW.run_diagnosis(incident_id)


def approve_and_execute(incident_id: str, approver: str) -> IncidentState:
    return _DEFAULT_WORKFLOW.approve_and_execute(incident_id, approver)
