"""Synchronous protocol adapter for the two local MCP service boundaries."""

from typing import Any, Dict, List

from mcp_servers.deploy_server import list_deploys, rollback
from mcp_servers.obs_server import get_metrics, query_logs
from shared.schema import DeployRecord, LogEntry, MetricSnapshot


class MCPClient:
    def gather_observability(self, incident_id: str) -> tuple[MetricSnapshot, List[LogEntry]]:
        metric_payload = get_metrics(incident_id)
        log_payload = query_logs(incident_id, limit=50)
        if metric_payload.get("status") != "ok" or log_payload.get("status") != "ok":
            raise LookupError(metric_payload.get("error") or log_payload.get("error"))
        return MetricSnapshot(**metric_payload["metrics"]), [LogEntry(**x) for x in log_payload["logs"]]

    def deployments(self, service: str) -> List[DeployRecord]:
        payload = list_deploys(service, limit=10)
        return [DeployRecord(**item) for item in payload.get("deploys", [])]

    def execute_rollback(self, *, service: str, target_version: str, incident_id: str, approved_by: str, reason: str) -> Dict[str, Any]:
        return rollback(service, target_version, incident_id, approved_by, reason)
