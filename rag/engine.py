"""Self-Correcting Agentic RAG Pipeline Orchestrator (T-06).

Executes:
  1. Source selection (`select_sources`)
  2. Strict `service` + `version` retrieval (`retrieve_chunks`)
  3. Relevance grading (`grade_chunks`, threshold = MIN_RAG_RELEVANCE_SCORE)
  4. Single query rewrite + retry if < 1 operational (runbook/postmortem) chunk passes
  5. Grounded `[DOC-ID]` synthesis or explicit abstention (`abstained=True`)
"""

from typing import List, Optional

from rag.grader import grade_chunks, rewrite_query
from rag.retriever import retrieve_chunks
from rag.router import select_sources
from shared.config import KB_DIR, MIN_RAG_RELEVANCE_SCORE
from shared.schema import RAGChunk, RAGResponse


def _has_operational_evidence(chunks: List[RAGChunk]) -> bool:
    return any(c.source_type in {"runbook", "postmortem"} for c in chunks)


def query_knowledge_base(
    service: str,
    version: str,
    symptom: str,
    stage: str = "diagnosis",
    kb_dir: str = KB_DIR,
) -> RAGResponse:
    """Run the 5-step Agentic RAG pipeline and return a typed `RAGResponse`."""
    selected_sources = select_sources(symptom=symptom, stage=stage)

    # Step 1: Initial filtered retrieval & grading
    raw_chunks = retrieve_chunks(
        service=service,
        version=version,
        query=symptom,
        selected_sources=selected_sources,
        kb_dir=kb_dir,
    )
    graded = grade_chunks(raw_chunks, min_score=MIN_RAG_RELEVANCE_SCORE)

    # Step 2: Conditional query rewrite if no runbook/postmortem passed grading
    rewrite_triggered = False
    rewritten: Optional[str] = None
    if not _has_operational_evidence(graded):
        rewrite_triggered = True
        rewritten = rewrite_query(original_query=symptom, service=service, version=version)
        retry_chunks = retrieve_chunks(
            service=service,
            version=version,
            query=rewritten,
            selected_sources=["ownership", "runbook", "postmortem"],
            kb_dir=kb_dir,
        )
        graded = grade_chunks(retry_chunks, min_score=MIN_RAG_RELEVANCE_SCORE)
        if _has_operational_evidence(graded):
            for src in ("runbook", "postmortem"):
                if src not in selected_sources:
                    selected_sources.append(src)

    # Step 3: Abstain if zero graded chunks pass after rewrite
    if not graded:
        return RAGResponse(
            selected_sources=list(selected_sources),
            original_query=symptom,
            rewritten_query=rewritten,
            rewrite_triggered=rewrite_triggered,
            graded_chunks=[],
            cited_doc_ids=[],
            abstained=True,
            summary=(
                f"Insufficient knowledge / No matching runbook or postmortem found for "
                f"{service} {version}."
            ),
        )

    # Step 4: Synthesize grounded summary with explicit [DOC-ID] citations
    cited_ids: List[str] = []
    evidence_lines: List[str] = []
    for chunk in graded:
        if chunk.doc_id not in cited_ids:
            cited_ids.append(chunk.doc_id)
        snippet = " ".join(chunk.content.splitlines()).strip()
        if len(snippet) > 220:
            snippet = snippet[:217].rstrip() + "..."
        evidence_lines.append(f"[{chunk.doc_id}] ({chunk.title}): {snippet}")

    return RAGResponse(
        selected_sources=list(selected_sources),
        original_query=symptom,
        rewritten_query=rewritten,
        rewrite_triggered=rewrite_triggered,
        graded_chunks=graded,
        cited_doc_ids=cited_ids,
        abstained=False,
        summary=" | ".join(evidence_lines),
    )
