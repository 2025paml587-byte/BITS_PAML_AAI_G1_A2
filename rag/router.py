"""Corpus Source Router for Agentic RAG (T-06).

Selects which knowledge base corpora (`ownership`, `runbook`, `postmortem`)
to query based on the diagnostic stage and incoming symptom text.
"""

from typing import List, Literal

SourceType = Literal["ownership", "runbook", "postmortem"]


def select_sources(
    symptom: str,
    stage: str = "diagnosis",
) -> List[SourceType]:
    """Choose target KB corpora in priority order for the given symptom & stage.

    Rules (per Architecture Spec Section 3.2):
      1. `ownership` is always consulted first to confirm service tier, owner, and SLA.
      2. `runbook` is included for active symptoms, triage, and remediation steps.
      3. `postmortem` is prioritized when symptoms indicate recurring patterns,
         deploys/config regressions, or database saturation, and during postmortem drafting.
    """
    text = (symptom or "").lower()
    stage_norm = (stage or "diagnosis").strip().lower()

    selected: List[SourceType] = ["ownership"]

    if stage_norm in {"triage", "ownership"}:
        return selected

    if stage_norm == "postmortem":
        selected.extend(["postmortem", "runbook"])
        return selected

    # Default diagnosis / verification routing
    selected.append("runbook")

    postmortem_triggers = (
        "deploy",
        "release",
        "regression",
        "postmortem",
        "recurring",
        "outage",
        "pool",
        "index",
        "slow",
        "oom",
        "crashloop",
        "503",
        "500",
    )
    if any(tok in text for tok in postmortem_triggers):
        selected.append("postmortem")

    return selected
