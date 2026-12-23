"""A2A 1.0 HTTP client for the independently deployed DB Specialist Agent."""

import httpx

from shared.config import A2A_DB_AGENT_URL
from shared.schema import A2ATaskRequest, A2ATaskResponse


class A2AClient:
    def __init__(self, base_url: str = A2A_DB_AGENT_URL, timeout: float = 5.0) -> None:
        self.base_url, self.timeout = base_url.rstrip("/"), timeout

    def diagnose(self, request: A2ATaskRequest) -> A2ATaskResponse:
        payload = {"id": request.task_id, "message": {"role": "user", "parts": [{"type": "data", "data": request.model_dump()}]}}
        response = httpx.post(f"{self.base_url}/tasks/send", json=payload, timeout=self.timeout)
        response.raise_for_status()
        candidate = response.json()
        candidate = candidate.get("result", candidate)
        if "artifacts" in candidate:
            artifacts = candidate.get("artifacts") or []
            if not artifacts:
                raise ValueError("A2A task completed without a diagnostic artifact")
            candidate = artifacts[0].get("data", artifacts[0])
        return A2ATaskResponse(**candidate)
