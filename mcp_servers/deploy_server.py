"""MCP Deployment & Rollback Server — T-08 (MCP Python SDK v2 / 2026-07-28).

Exposes deployment tools over Model Context Protocol (MCP 2026-07-28) using
MCPServer, cleanly separating:
  1. `list_deploys` (READ): Safe, non-mutating lookup of deployment history.
  2. `rollback` (PRIVILEGED_WRITE): Mutating production rollback operation
     strictly gated by non-empty `approved_by` human approval, immutable audit
     logging, and real state persistence to `deploy_history.json`.
"""

import json
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List

from mcp.server.mcpserver import MCPServer

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from shared.config import DATA_DIR
from shared.schema import DeployRecord

mcp = MCPServer(
    name="mcp-deployment",
    title="Production Deployment & Rollback MCP Server",
    version="1.0.0",
    instructions=(
        "Deployment control-plane server. `list_deploys` is a safe read-only "
        "query. `rollback` is a privileged mutating action that MUST NEVER be "
        "invoked without explicit human-in-the-loop approval (`approved_by`)."
    ),
)

DEPLOYS_FILE = os.path.join(DATA_DIR, "deploy_history.json")
AUDIT_LOG_FILE = os.path.join(DATA_DIR, "mcp_audit.jsonl")


def _load_deploys() -> Dict[str, List[Dict[str, Any]]]:
    if not os.path.exists(DEPLOYS_FILE):
        raise FileNotFoundError(
            f"Deploy history not found at {DEPLOYS_FILE}. Run `python scripts/seed_data.py` first."
        )
    with open(DEPLOYS_FILE, "r", encoding="utf-8") as f:
        raw = json.load(f)

    # Support both {service: [records...]} dict and flat [record, ...] list schemas
    if isinstance(raw, list):
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for rec in raw:
            svc = rec.get("service", "unknown")
            grouped.setdefault(svc, []).append(rec)
        return grouped
    return raw


def _save_deploys(store: Dict[str, List[Dict[str, Any]]]) -> None:
    # Preserve the on-disk format (list vs dict) produced by seed_data.py
    preserve_list = False
    if os.path.exists(DEPLOYS_FILE):
        with open(DEPLOYS_FILE, "r", encoding="utf-8") as f:
            existing = json.load(f)
        preserve_list = isinstance(existing, list)

    payload: Any = (
        [rec for recs in store.values() for rec in recs]
        if preserve_list
        else store
    )
    with open(DEPLOYS_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def _append_audit_event(event: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(AUDIT_LOG_FILE), exist_ok=True)
    with open(AUDIT_LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")


@mcp.tool()
def list_deploys(service: str, limit: int = 10) -> Dict[str, Any]:
    """List recent deployments for a production service (READ-ONLY).

    Args:
        service: Microservice name (e.g., 'payments-api', 'auth-service').
        limit: Maximum number of deployment records to return (default: 10).
    """
    store = _load_deploys()
    raw_records = store.get(service)
    if raw_records is None:
        return {
            "status": "not_found",
            "server": "mcp-deployment",
            "protocol_version": "2026-07-28",
            "access_mode": "READ",
            "service": service,
            "deploys": [],
            "error": f"No deployment records found for service={service}",
        }

    validated = [DeployRecord(**rec).model_dump() for rec in raw_records[:limit]]
    return {
        "status": "ok",
        "server": "mcp-deployment",
        "protocol_version": "2026-07-28",
        "access_mode": "READ",
        "service": service,
        "count": len(validated),
        "deploys": validated,
    }


@mcp.tool()
def rollback(
    service: str,
    target_version: str,
    incident_id: str,
    approved_by: str,
    reason: str = "Automated incident triage remediation",
) -> Dict[str, Any]:
    """Execute a privileged production rollback for a service (PRIVILEGED WRITE — HITL GATED).

    Args:
        service: Target microservice to roll back (e.g., 'payments-api').
        target_version: Known-good version tag to restore (e.g., 'v2.13.9').
        incident_id: Associated incident ID (e.g., 'INC-01').
        approved_by: Mandatory human approver identifier (must be non-empty).
        reason: Audit justification for the rollback.
    """
    approver = (approved_by or "").strip()
    if not approver:
        rejected_event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "server": "mcp-deployment",
            "tool": "rollback",
            "decision": "DENIED_MISSING_APPROVAL",
            "service": service,
            "target_version": target_version,
            "incident_id": incident_id,
            "approved_by": approver,
        }
        _append_audit_event(rejected_event)
        return {
            "status": "denied",
            "server": "mcp-deployment",
            "protocol_version": "2026-07-28",
            "access_mode": "PRIVILEGED_WRITE",
            "error": "HITL_APPROVAL_REQUIRED: `approved_by` must be a non-empty human approver ID.",
        }

    store = _load_deploys()
    if service not in store:
        return {
            "status": "not_found",
            "server": "mcp-deployment",
            "protocol_version": "2026-07-28",
            "access_mode": "PRIVILEGED_WRITE",
            "error": f"Unknown service '{service}' in deployment store.",
        }

    service_deploys = store[service]
    previous_active = next(
        (d["version"] for d in service_deploys if d.get("status") == "ACTIVE"),
        service_deploys[0]["version"] if service_deploys else "unknown",
    )

    for rec in service_deploys:
        if rec.get("status") == "ACTIVE":
            rec["status"] = "ROLLED_BACK"

    now_iso = datetime.now(timezone.utc).isoformat()
    rollback_deploy_id = f"dep-rb-{int(datetime.now(timezone.utc).timestamp())}"
    new_record = DeployRecord(
        deploy_id=rollback_deploy_id,
        service=service,
        version=target_version,
        previous_version=previous_active,
        timestamp=now_iso,
        author=f"rollback-bot (approved by {approver})",
        status="ACTIVE",
        change_summary=f"ROLLBACK from {previous_active} to {target_version} [{incident_id}]: {reason}",
    )


    service_deploys.insert(0, new_record.model_dump())
    _save_deploys(store)

    audit_event = {
        "timestamp": now_iso,
        "server": "mcp-deployment",
        "tool": "rollback",
        "decision": "EXECUTED",
        "service": service,
        "incident_id": incident_id,
        "from_version": previous_active,
        "to_version": target_version,
        "deploy_id": rollback_deploy_id,
        "approved_by": approver,
        "reason": reason,
    }
    _append_audit_event(audit_event)

    return {
        "status": "rolled_back",
        "server": "mcp-deployment",
        "protocol_version": "2026-07-28",
        "access_mode": "PRIVILEGED_WRITE",
        "service": service,
        "incident_id": incident_id,
        "previous_version": previous_active,
        "active_version": target_version,
        "deploy_id": rollback_deploy_id,
        "approved_by": approver,
        "timestamp": now_iso,
    }


if __name__ == "__main__":
    mcp.run()
