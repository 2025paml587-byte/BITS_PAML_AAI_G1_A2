"""Role 2 workflow tests with protocol dependencies replaced by deterministic fakes."""

from shared.schema import DeployRecord, LogEntry, MetricSnapshot
from orchestrator.workflow import IncidentWorkflow


class FakeMCP:
    def gather_observability(self, incident_id):
        return MetricSnapshot(service="payments-api", cpu_pct=50, memory_mb=1000, p95_latency_ms=900, error_rate_pct=42, request_rps=100, db_pool_active=20), [LogEntry(timestamp="2026-12-20T01:00:00Z", level="ERROR", service="payments-api", message="NullPointerException after deploy")]

    def deployments(self, service):
        if service == "payments-api":
            return [DeployRecord(deploy_id="DEPLOY-211", service=service, version="v2.1.1", previous_version="v2.1.0", timestamp="2026-12-20T01:00:00Z", author="ci-bot", change_summary="regression", status="ACTIVE")]
        return []

    def execute_rollback(self, **kwargs):
        return {"status": "rolled_back", "active_version": kwargs["target_version"], "approved_by": kwargs["approved_by"]}


class OfflineA2A:
    def diagnose(self, request):
        raise ValueError("Role 3 service is offline")


def test_rollback_pauses_until_named_approval():
    workflow = IncidentWorkflow(FakeMCP(), OfflineA2A())
    state = workflow.run_diagnosis("INC-01")
    assert state.proposed_action.tool == "rollback"
    assert state.execution_result["status"] == "PENDING_APPROVAL"
    assert state.loop_count <= 3
    try:
        workflow.approve_and_execute("INC-01", " ")
        assert False, "blank approver must fail"
    except ValueError:
        pass
    completed = workflow.approve_and_execute("INC-01", "Chetan_SRE")
    assert completed.execution_result["status"] == "rolled_back"
    assert completed.approved_by == "Chetan_SRE"
    assert "[RB-PAY-01]" in completed.postmortem_md


def test_benign_incident_closes_without_privileged_write():
    workflow = IncidentWorkflow(FakeMCP(), OfflineA2A())
    state = workflow.run_diagnosis("INC-07")
    assert state.triage_category == "benign"
    assert state.proposed_action.tool == "no_op"
    assert state.execution_result["status"] == "no_action"
    assert state.postmortem_md.startswith("# Incident Postmortem")
