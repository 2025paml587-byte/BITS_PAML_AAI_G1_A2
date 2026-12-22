"""Unit & Behavioral Tests for Agentic RAG Pipeline (T-05 & T-06)."""

import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from rag.engine import query_knowledge_base
from rag.grader import grade_chunks, rewrite_query
from rag.retriever import retrieve_chunks
from rag.router import select_sources


def test_source_router_selects_corpora_by_stage_and_symptom():
    triage_sources = select_sources("high latency", stage="triage")
    assert triage_sources == ["ownership"]

    diag_sources = select_sources("HTTP 500 surge after v2.1.1 deploy regression", stage="diagnosis")
    assert diag_sources[0] == "ownership"
    assert "runbook" in diag_sources
    assert "postmortem" in diag_sources


def test_strict_service_and_version_filtering():
    # payments-api v2.1.1 exists; payments-api v9.9.9 must not leak v2.1.1 docs
    valid_chunks = retrieve_chunks("payments-api", "v2.1.1", "HTTP 500 checkout NullPointerException")
    assert any(c.doc_id == "RB-PAY-01" for c in valid_chunks)

    wrong_version_chunks = retrieve_chunks("payments-api", "v9.9.9", "HTTP 500 checkout NullPointerException")
    assert wrong_version_chunks == []


def test_query_rewrite_on_terse_symptom():
    # Terse single-token query triggers rewrite and retrieves RB-INV-03
    resp = query_knowledge_base(
        service="inventory-api",
        version="v1.8.0",
        symptom="deadlock",
    )
    assert resp.abstained is False
    assert "RB-INV-03" in resp.cited_doc_ids
    assert all(c.relevance_score >= 0.45 for c in resp.graded_chunks)

    rewritten = rewrite_query("deadlock", "inventory-api", "v1.8.0")
    assert "inventory_items" in rewritten


def test_grounded_citations_for_seeded_incidents():
    # INC-01: Deploy regression -> rollback runbook + postmortem
    inc01 = query_knowledge_base("payments-api", "v2.1.1", "42% HTTP 500 NullPointerException after deploy")
    assert inc01.abstained is False
    assert "RB-PAY-01" in inc01.cited_doc_ids
    assert "[RB-PAY-01]" in inc01.summary

    # INC-02: Orders DB pool saturation -> PM-ORD-04 + RB-ORD-02
    inc02 = query_knowledge_base("orders-service", "v1.4.0", "P95 latency 4800ms DB connection pool saturated")
    assert inc02.abstained is False
    assert "PM-ORD-04" in inc02.cited_doc_ids

    # INC-06: Search upstream timeout -> RB-SRCH-05 + OWN-SRCH (no rollback)
    inc06 = query_knowledge_base("search-service", "v4.1.0", "Upstream Elasticsearch 504 timeout")
    assert inc06.abstained is False
    assert "RB-SRCH-05" in inc06.cited_doc_ids
    assert "OWN-SRCH" in inc06.cited_doc_ids


def test_abstention_on_unknown_service_version():
    # INC-08: analytics-engine v0.9.0 has zero KB entries -> must abstain safely
    inc08 = query_knowledge_base(
        service="analytics-engine",
        version="v0.9.0",
        symptom="UnsupportedParquetFrameMagic binary error",
    )
    assert inc08.abstained is True
    assert inc08.rewrite_triggered is True
    assert inc08.graded_chunks == []
    assert inc08.cited_doc_ids == []
    assert "No matching runbook or postmortem found" in inc08.summary
