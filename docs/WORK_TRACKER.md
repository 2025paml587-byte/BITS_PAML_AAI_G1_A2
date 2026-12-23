# Group 1 Assignment 2 Work Tracker

| Role | Member | Scope | Status | Branch |
|---|---|---|---|---|
| Role 1 — RAG & MCP | Bhallamudi Venkata Srinivas Kiran | Shared schema, seed data, KB, RAG, MCP servers | Complete | `feat/m1-a2-rag-mcp-lead` |
| Role 2 — Orchestrator, Cyclic Workflow & UI | Chetan Raghav (`2025paml605`) | Eight-stage workflow, MCP/A2A adapters, approval gate, postmortem, Streamlit UI | Complete | `feat/m2-a2-orchestrator-ui` |
| Role 3 — A2A DB Specialist & Telemetry | Sourav/Anisha — unclaimed in source role matrix | A2A service and incident enrichment | Pending | — |
| Role 4 — Guardrails & Evaluation | Sourav/Anisha — unclaimed in source role matrix | Four guardrail boundaries and benchmark | Pending | — |

## Role 2 completion evidence

- Eight named stages implemented with a verification loop bounded by `MAX_VERIFY_LOOPS` (3).
- DB incidents conditionally delegate through the A2A 1.0 adapter and safely continue if Role 3 is unavailable.
- Rollback enters `PENDING_APPROVAL`; execution requires a non-empty named approver.
- Postmortems include the hypothesis, evidence, citations, action, approver, outcome, and loop count.
- Streamlit provides incident selection, workflow state/trace, approval controls, postmortem, and audit views.
- Focused tests cover approval enforcement and benign no-op closure.
