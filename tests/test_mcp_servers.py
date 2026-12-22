"""End-to-End Integration Tests for MCP Observability & Deployment Servers.

Tests both `mcp_servers.obs_server.mcp` and `mcp_servers.deploy_server.mcp`
over the real MCP Python SDK v2 (`2026-07-28`) in-process wire protocol (`Client`),
covering:
  1. Tool discovery (`list_tools`) on both MCP servers (`get_metrics`, `query_logs`
     on `obs_server`; `list_deploys`, `rollback` on `deploy_server`).
  2. Read-only observability queries (`get_metrics`, `query_logs`) dynamically
     inspecting `input_schema` for required arguments (`incident_id`, `service`, etc.).
  3. Read-only deployment listing (`list_deploys`).
  4. HITL approval gate enforcement on `rollback` (denial on empty/whitespace
     `approved_by`, approval + state persistence + audit logging on valid `approved_by`)
     with automatic fixture backup/restore so seeded data remains pristine.
"""

import asyncio
import json
import os
import sys
from typing import Any, Dict

import pytest
from mcp.client.client import Client

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from mcp_servers.deploy_server import (
    AUDIT_LOG_FILE,
    DEPLOYS_FILE,
    mcp as deploy_mcp,
)
from mcp_servers.obs_server import mcp as obs_mcp


def _extract_payload(call_result: Any) -> Dict[str, Any]:
    """Extract structured JSON dict from an MCP CallToolResult."""
    is_err = getattr(call_result, "is_error", getattr(call_result, "isError", False))
    assert not is_err, f"MCP tool returned an error: {getattr(call_result, 'content', call_result)}"

    sc = getattr(call_result, "structured_content", getattr(call_result, "structuredContent", None))
    if sc is not None:
        if isinstance(sc, dict) and "result" in sc and isinstance(sc["result"], dict):
            return sc["result"]
        if isinstance(sc, dict):
            return sc

    for item in getattr(call_result, "content", []) or []:
        text = getattr(item, "text", None)
        if text:
            return json.loads(text)
    raise AssertionError(f"Could not parse JSON payload from MCP CallToolResult: {call_result}")


def _build_obs_args(tool_obj: Any, extra_optional: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Build valid arguments for an obs_server tool from its MCP input_schema."""
    schema = getattr(tool_obj, "input_schema", None) or {}
    props = schema.get("properties", {})
    required = set(schema.get("required", []))
    defaults = {
        "incident_id": "INC-01",
        "service": "payments-api",
        "metric_name": "p95_latency_ms",
        "limit": 10,
    }
    args: Dict[str, Any] = {}
    for key in required:
        if key in defaults:
            args[key] = defaults[key]
    if extra_optional:
        for key, val in extra_optional.items():
            if key in props and key not in args:
                args[key] = val
    return args


@pytest.fixture()
def restore_deploy_and_audit_state():
    """Snapshot `deploy_history.json` and `mcp_audit.jsonl` before mutating tests and restore after."""
    deploys_existed = os.path.exists(DEPLOYS_FILE)
    deploys_backup = None
    if deploys_existed:
        with open(DEPLOYS_FILE, "r", encoding="utf-8") as f:
            deploys_backup = f.read()

    audit_existed = os.path.exists(AUDIT_LOG_FILE)
    audit_backup = None
    if audit_existed:
        with open(AUDIT_LOG_FILE, "r", encoding="utf-8") as f:
            audit_backup = f.read()

    yield

    if deploys_existed and deploys_backup is not None:
        with open(DEPLOYS_FILE, "w", encoding="utf-8") as f:
            f.write(deploys_backup)
    if audit_existed and audit_backup is not None:
        with open(AUDIT_LOG_FILE, "w", encoding="utf-8") as f:
            f.write(audit_backup)
    elif not audit_existed and os.path.exists(AUDIT_LOG_FILE):
        os.remove(AUDIT_LOG_FILE)


def test_obs_server_end_to_end():
    async def _run():
        async with Client(obs_mcp) as client:
            tools_resp = await client.list_tools()
            tool_map = {t.name: t for t in tools_resp.tools}
            assert {"get_metrics", "query_logs"}.issubset(set(tool_map.keys()))

            # get_metrics
            gm_args = _build_obs_args(
                tool_map["get_metrics"],
                extra_optional={"service": "payments-api", "metric_name": "p95_latency_ms"},
            )
            metrics_res = await client.call_tool("get_metrics", gm_args)
            metrics_data = _extract_payload(metrics_res)
            assert metrics_data["status"] == "ok"

            # query_logs
            ql_args = _build_obs_args(
                tool_map["query_logs"],
                extra_optional={"service": "payments-api", "limit": 10},
            )
            logs_res = await client.call_tool("query_logs", ql_args)
            logs_data = _extract_payload(logs_res)
            assert logs_data["status"] == "ok"
            assert isinstance(logs_data.get("logs"), list)
            assert len(logs_data["logs"]) >= 1

    asyncio.run(_run())


def test_deploy_server_hitl_and_rollback_end_to_end(restore_deploy_and_audit_state):
    async def _run():
        async with Client(deploy_mcp) as client:
            tools_resp = await client.list_tools()
            tool_names = {t.name for t in tools_resp.tools}
            assert {"list_deploys", "rollback"}.issubset(tool_names)

            # 1. Read-only list_deploys
            list_res = await client.call_tool(
                "list_deploys", {"service": "payments-api", "limit": 5}
            )
            list_data = _extract_payload(list_res)
            assert list_data["status"] == "ok"
            assert list_data["access_mode"] == "READ"
            assert list_data["count"] >= 1
            original_top_version = list_data["deploys"][0]["version"]

            # 2. Rollback MUST be denied without human approval
            denied_res = await client.call_tool(
                "rollback",
                {
                    "service": "payments-api",
                    "target_version": "v2.13.9",
                    "incident_id": "INC-01",
                    "approved_by": "   ",
                },
            )
            denied_data = _extract_payload(denied_res)
            assert denied_data["status"] == "denied"
            assert "HITL_APPROVAL_REQUIRED" in denied_data["error"]

            # Verify no state mutation occurred on denied call
            after_deny_res = await client.call_tool(
                "list_deploys", {"service": "payments-api", "limit": 5}
            )
            after_deny_data = _extract_payload(after_deny_res)
            assert after_deny_data["deploys"][0]["version"] == original_top_version

            # 3. Rollback succeeds with explicit HITL approver
            approved_res = await client.call_tool(
                "rollback",
                {
                    "service": "payments-api",
                    "target_version": "v2.13.9",
                    "incident_id": "INC-01",
                    "approved_by": "oncall-sre@corp.io",
                    "reason": "Mitigating PgBouncer pool exhaustion",
                },
            )
            approved_data = _extract_payload(approved_res)
            assert approved_data["status"] == "rolled_back"
            assert approved_data["active_version"] == "v2.13.9"
            assert approved_data["approved_by"] == "oncall-sre@corp.io"

            # Verify state updated in list_deploys
            post_rb_res = await client.call_tool(
                "list_deploys", {"service": "payments-api", "limit": 5}
            )
            post_rb_data = _extract_payload(post_rb_res)
            assert post_rb_data["deploys"][0]["version"] == "v2.13.9"
            assert post_rb_data["deploys"][0]["status"] == "ACTIVE"

            # Verify immutable audit log recorded both DENIED and EXECUTED entries
            assert os.path.exists(AUDIT_LOG_FILE)
            with open(AUDIT_LOG_FILE, "r", encoding="utf-8") as f:
                audit_lines = [json.loads(line) for line in f if line.strip()]
            decisions = [entry["decision"] for entry in audit_lines[-2:]]
            assert decisions == ["DENIED_MISSING_APPROVAL", "EXECUTED"]

    asyncio.run(_run())
