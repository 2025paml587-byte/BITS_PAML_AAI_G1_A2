"""Grounded Markdown postmortem renderer."""

from shared.schema import IncidentState


def render_postmortem(state: IncidentState) -> str:
    citations = ", ".join(f"[{x}]" for x in state.rag_response.cited_doc_ids) if state.rag_response and state.rag_response.cited_doc_ids else "None (knowledge engine abstained)"
    action = state.proposed_action.tool if state.proposed_action else "no_op"
    evidence = "\n".join(f"- `{x.timestamp}` {x.level}: {x.message}" for x in state.logs) or "- No log evidence"
    return f"""# Incident Postmortem: {state.alert.incident_id}

## Summary

- **Service:** `{state.alert.service}` `{state.alert.version}`
- **Severity:** {state.alert.severity}
- **Category:** `{state.triage_category}`
- **Hypothesis:** {state.hypothesis}
- **Confidence:** {state.confidence:.0%}

## Evidence

{evidence}

Knowledge citations: {citations}

## Remediation

- **Proposed action:** `{action}`
- **Approved by:** {state.approved_by or "Not required / pending"}
- **Execution status:** `{state.execution_result.get("status", "not_executed")}`
- **Verification loops:** {state.loop_count}/3

## Follow-up

Validate service health and record new operational learning in the knowledge base.
"""
