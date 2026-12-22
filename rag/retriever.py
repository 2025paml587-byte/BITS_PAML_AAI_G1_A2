"""Hybrid BM25 + TF-IDF Retriever with strict service & version metadata filtering."""

import json
import os
import re
from typing import Any, Dict, List, Optional, Sequence

from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from shared.config import KB_DIR
from shared.schema import RAGChunk

TOKEN_PATTERN = re.compile(r"[a-z0-9_.-]+")


def _tokenize(text: str) -> List[str]:
    return TOKEN_PATTERN.findall((text or "").lower())


def _parse_frontmatter(raw_text: str) -> tuple[Dict[str, str], str]:
    lines = raw_text.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        return {}, raw_text.strip()

    meta: Dict[str, str] = {}
    end_idx = None
    for idx in range(1, len(lines)):
        line = lines[idx].strip()
        if line == "---":
            end_idx = idx
            break
        if ":" in line:
            key, val = line.split(":", 1)
            meta[key.strip()] = val.strip()

    if end_idx is None:
        return {}, raw_text.strip()

    body = "\n".join(lines[end_idx + 1 :]).strip()
    return meta, body


def load_kb_documents(kb_dir: str = KB_DIR) -> List[Dict[str, Any]]:
    """Load all runbooks, postmortems, and ownership entries from disk."""
    docs: List[Dict[str, Any]] = []

    folder_map = {
        "runbooks": "runbook",
        "postmortems": "postmortem",
    }
    for sub_dir, default_type in folder_map.items():
        target_dir = os.path.join(kb_dir, sub_dir)
        if not os.path.isdir(target_dir):
            continue
        for fname in sorted(os.listdir(target_dir)):
            if not fname.endswith(".md"):
                continue
            fpath = os.path.join(target_dir, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                meta, body = _parse_frontmatter(f.read())
            if not meta.get("doc_id"):
                continue
            docs.append(
                {
                    "doc_id": meta["doc_id"],
                    "source_type": meta.get("source_type", default_type),
                    "service": meta.get("service", ""),
                    "version": meta.get("version", "all"),
                    "title": meta.get("title", fname),
                    "content": body,
                }
            )

    ownership_file = os.path.join(kb_dir, "ownership", "service_ownership.json")
    if os.path.isfile(ownership_file):
        with open(ownership_file, "r", encoding="utf-8") as f:
            entries = json.load(f)
        for item in entries:
            if not item.get("doc_id"):
                continue
            summary = (
                f"Service {item.get('service')} ({item.get('tier', 'Tier-2')}) is owned by "
                f"{item.get('owner_team', 'SRE')} (on-call lead: {item.get('oncall_lead', 'oncall')}, "
                f"Slack: {item.get('oncall_slack', '#oncall')}, SLA P95: {item.get('sla_p95_ms', 'N/A')}ms, "
                f"dependencies: {', '.join(item.get('dependencies', []))})."
            )
            docs.append(
                {
                    "doc_id": item["doc_id"],
                    "source_type": item.get("source_type", "ownership"),
                    "service": item.get("service", ""),
                    "version": item.get("version", "all"),
                    "title": item.get("title", f"Ownership - {item.get('service', '')}"),
                    "content": summary,
                }
            )

    return docs


def retrieve_chunks(
    service: str,
    version: str,
    query: str,
    selected_sources: Optional[Sequence[str]] = None,
    top_k: int = 5,
    kb_dir: str = KB_DIR,
) -> List[RAGChunk]:
    """Filter KB by service + version (with version='all' fallback) and rank with BM25 + TF-IDF."""
    all_docs = load_kb_documents(kb_dir=kb_dir)
    allowed_sources = set(selected_sources) if selected_sources else {"runbook", "postmortem", "ownership"}

    filtered = [
        d
        for d in all_docs
        if d["service"] == service
        and d["source_type"] in allowed_sources
        and (d["version"] == version or d["version"] == "all")
    ]
    if not filtered:
        return []

    corpus_texts = [f"{d['title']} {d['content']}" for d in filtered]
    tokenized_corpus = [_tokenize(txt) for txt in corpus_texts]
    query_tokens = _tokenize(query)

    # 1. BM25 lexical scores (clamped >= 0 for small per-service corpora)
    bm25 = BM25Okapi(tokenized_corpus)
    raw_bm25 = [max(0.0, float(s)) for s in (bm25.get_scores(query_tokens) if query_tokens else [0.0] * len(filtered))]
    max_bm25 = max(raw_bm25) if raw_bm25 else 0.0
    norm_bm25 = [s / max_bm25 if max_bm25 > 0 else 0.0 for s in raw_bm25]

    # 2. TF-IDF cosine similarity scores
    try:
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        tfidf_matrix = vectorizer.fit_transform(corpus_texts)
        query_vec = vectorizer.transform([query or ""])
        tfidf_scores = cosine_similarity(query_vec, tfidf_matrix).flatten().tolist()
    except ValueError:
        tfidf_scores = [0.0] * len(filtered)

    # 3. Domain-token recall so exact technical symptom matches score >= 0.45 even in 2-doc subsets
    stop_tokens = {"the", "and", "for", "with", "from", "after", "when", "into", "api", "service"}
    sig_query = {t for t in query_tokens if len(t) > 1 and t not in stop_tokens}

    ranked: List[RAGChunk] = []
    for idx, doc in enumerate(filtered):
        doc_tokens = set(tokenized_corpus[idx])
        recall = len(sig_query & doc_tokens) / max(len(sig_query), 1) if sig_query else 0.0
        if doc["source_type"] == "ownership":
            score = max(0.55, round(0.30 * norm_bm25[idx] + 0.30 * tfidf_scores[idx] + 0.40 * recall, 4))
        else:
            score = round(0.25 * norm_bm25[idx] + 0.30 * tfidf_scores[idx] + 0.45 * recall, 4)

        ranked.append(
            RAGChunk(
                doc_id=doc["doc_id"],
                source_type=doc["source_type"],
                service=doc["service"],
                version=doc["version"],
                title=doc["title"],
                content=doc["content"],
                relevance_score=min(1.0, score),
            )
        )

    ranked.sort(key=lambda c: c.relevance_score, reverse=True)
    return ranked[:top_k]
