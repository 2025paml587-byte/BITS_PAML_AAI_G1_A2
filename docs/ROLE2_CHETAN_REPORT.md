# Role 2 Completion Report — Chetan Raghav

## Ownership

Role 2: Orchestrator, Cyclic Workflow & UI Lead (`2025paml605@wilp.bits-pilani.ac.in`).

## Work completed

- `orchestrator/workflow.py`: deterministic eight-stage incident state machine with category branching, two-signal verification, a maximum of three retries, safe abstention, action proposal, approval pause, execution, and postmortem generation.
- `orchestrator/mcp_client.py`: typed adapter for observability/deployment reads and the separately gated rollback write.
- `orchestrator/a2a_client.py`: A2A 1.0 task adapter for the independent DB Specialist service.
- `orchestrator/postmortem.py`: grounded Markdown incident report with explicit knowledge citations.
- `app.py`: Streamlit operator dashboard with alert selection, state/trace visualization, named rollback approval, postmortem display, and audit viewer.
- `tests/test_orchestrator.py`: isolated workflow tests proving rollback approval enforcement and benign no-op handling.

## Architecture and safety decisions

The workflow consumes the existing shared Pydantic contracts without changing another member's owned schema. Read-only evidence collection and privileged rollback remain separate. Rollbacks cannot execute during diagnosis; the state is retained as `PENDING_APPROVAL` until a non-empty engineer name is supplied. Non-rollback remediations are recommendations because their execution tools belong to other roles or external control planes.

## Viva notes

- Conditional routing is driven by alert severity and symptom indicators.
- Verification requires at least two independent signals and cannot exceed three cycles.
- A2A is used for an autonomous specialist task; MCP is used for bounded tool calls.
- Human approval state is preserved separately from execution so an unapproved rollback cannot cross the write boundary.
