"""Chunk Relevance Grader & Query Rewriter for Agentic RAG (T-06)."""

import re
from typing import List

from shared.config import MIN_RAG_RELEVANCE_SCORE
from shared.schema import RAGChunk

EXPANSION_MAP = {
    "500": "HTTP 500 error exception checkout rollback",
    "503": "HTTP 503 CrashLoopBackOff configuration invalid URI rollback",
    "504": "HTTP 504 upstream timeout Elasticsearch circuit_breaker",
    "timeout": "upstream timeout latency connection pool exhaustion",
    "deadlock": "row-level lock contention transaction deadlock inventory_items sku_id",
    "lock": "row-level lock contention deadlock transaction wait",
    "pool": "database connection pool exhaustion saturation slow query index",
    "slow": "P95 latency slow query sequential scan composite index",
    "oom": "OOMKilled memory leak RSS unbounded cache rollback",
    "memory": "OOMKilled memory leak RSS unbounded cache rollback",
    "jitter": "transient latency spike benign baseline SLA healthy",
    "spike": "transient latency spike benign baseline SLA healthy",
    "leak": "connection leak cursor pool exhaustion export credentials",
}


def grade_chunks(
    chunks: List[RAGChunk],
    min_score: float = MIN_RAG_RELEVANCE_SCORE,
) -> List[RAGChunk]:
    """Keep only chunks meeting the minimum relevance threshold (default 0.45)."""
    return [c for c in chunks if c.relevance_score >= min_score]


def rewrite_query(original_query: str, service: str = "", version: str = "") -> str:
    """Expand terse or weak incident queries with SRE diagnostic terms."""
    tokens = re.findall(r"[a-z0-9_.-]+", (original_query or "").lower())
    expansions: List[str] = []
    for tok in tokens:
        if tok in EXPANSION_MAP and EXPANSION_MAP[tok] not in expansions:
            expansions.append(EXPANSION_MAP[tok])

    if not expansions:
        expansions.append("symptoms diagnostic verification remediation rollback runbook")

    prefix = f"{service} {version}".strip()
    return f"{prefix} {original_query} {' '.join(expansions)}".strip()
