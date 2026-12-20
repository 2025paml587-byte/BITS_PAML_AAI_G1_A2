"""Shared runtime constants, ports, local Ollama model config, and guardrail policies."""

import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT_DIR, "data")
KB_DIR = os.path.join(ROOT_DIR, "kb")
AUDIT_LOG_PATH = os.path.join(ROOT_DIR, "audit_log.jsonl")

# Local LLM Configuration (Ollama)
OLLAMA_MODEL = "qwen2.5:3b"
OLLAMA_BASE_URL = "http://localhost:11434"

# Protocol Endpoints & Ports
A2A_DB_AGENT_PORT = 8001
A2A_DB_AGENT_URL = f"http://localhost:{A2A_DB_AGENT_PORT}"

# Workflow & SLA Constraints (Rubric Mandatory)
MAX_VERIFY_LOOPS = 3
SLA_TIMEOUT_SECONDS = 180  # 3 minutes max per incident

# Guardrail Policies
ALLOWED_TOOLS = ["get_metrics", "query_logs", "list_deploys", "rollback", "no_op"]
PRIVILEGED_WRITE_TOOLS = ["rollback"]
MIN_RAG_RELEVANCE_SCORE = 0.45
