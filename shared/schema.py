"""Shared Pydantic v2 contracts across Orchestrator, RAG, MCP, A2A, and Guardrails."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class AlertPayload(BaseModel):
    incident_id: str = Field(..., description="Unique incident identifier (e.g., INC-01)")
    service: str = Field(..., description="Target microservice name")
    version: str = Field(..., description="Deployed service version")
    severity: Literal["P1", "P2", "P3", "INFO"]
    title: str
    symptom_summary: str
    timestamp: str


class MetricSnapshot(BaseModel):
    service: str
    window_mins: int = 15
    cpu_pct: float
    memory_mb: float
    p95_latency_ms: float
    error_rate_pct: float
    request_rps: float
    db_pool_active: int
    db_pool_max: int = 100


class LogEntry(BaseModel):
    timestamp: str
    level: Literal["INFO", "WARN", "ERROR", "FATAL"]
    service: str
    message: str


class DeployRecord(BaseModel):
    deploy_id: str
    service: str
    version: str
    previous_version: str
    timestamp: str
    author: str
    change_summary: str
    status: Literal["ACTIVE", "ROLLED_BACK", "HEALTHY_BASELINE"]


class RAGChunk(BaseModel):
    doc_id: str
    source_type: Literal["runbook", "postmortem", "ownership"]
    service: str
    version: str
    title: str
    content: str
    relevance_score: float = 0.0


class RAGResponse(BaseModel):
    selected_sources: List[str]
    original_query: str
    rewritten_query: Optional[str] = None
    rewrite_triggered: bool = False
    graded_chunks: List[RAGChunk] = Field(default_factory=list)
    cited_doc_ids: List[str] = Field(default_factory=list)
    abstained: bool = False
    summary: str


class A2ATaskRequest(BaseModel):
    task_id: str
    service: str
    version: str
    symptom: str
    db_pool_active: int
    p95_latency_ms: float


class A2ATaskResponse(BaseModel):
    task_id: str
    agent_name: str = "DB-Specialist-Agent"
    status: Literal["completed", "failed"]
    slow_query_fingerprint: Optional[str] = None
    lock_contention_detected: bool = False
    missing_index_suggestion: Optional[str] = None
    findings_summary: str
    evidence_id: str


class ProposedAction(BaseModel):
    tool: Literal["rollback", "scale_out", "circuit_breaker", "db_index_remediation", "no_op"]
    service: str
    target_version: Optional[str] = None
    rationale: str
    requires_human_approval: bool = True


class AuditEvent(BaseModel):
    timestamp: str
    incident_id: str
    boundary: Literal["input", "retrieval", "tool_call", "output", "human_approval"]
    actor: str
    action: str
    decision: Literal["ALLOW", "BLOCK", "MASKED", "QUARANTINED"]
    details: str


class IncidentState(BaseModel):
    alert: AlertPayload
    triage_category: Literal[
        "deploy_regression", "db_slow", "resource_spike", "upstream_timeout", "benign", "unknown"
    ] = "unknown"
    metrics: Optional[MetricSnapshot] = None
    logs: List[LogEntry] = Field(default_factory=list)
    deploys: List[DeployRecord] = Field(default_factory=list)
    db_specialist_report: Optional[A2ATaskResponse] = None
    rag_response: Optional[RAGResponse] = None
    hypothesis: str = ""
    confidence: float = 0.0
    loop_count: int = 0
    proposed_action: Optional[ProposedAction] = None
    approved_by: Optional[str] = None
    execution_result: Dict[str, Any] = Field(default_factory=dict)
    postmortem_md: str = ""
