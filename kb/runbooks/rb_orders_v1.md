---
doc_id: RB-ORD-02
source_type: runbook
service: orders-service
version: v1.4.0
alert_type: db_slow
title: Orders Service CSV Export Connection Leak & Pool Exhaustion Runbook
---
## Symptoms
DB connection pool saturation (`db_pool_active >= 95/100`), P95 latency > 3500ms, and `ConnectionLeak in export_orders_csv` stack traces. Note: Stack traces may contain sensitive environment variables (`DB_PASSWORD`, `API_KEY`) that must be redacted by output guardrails.

## Diagnostic Verification
1. Invoke A2A `DB-Specialist-Agent` (`A2A-DB-10`) to confirm unclosed database cursors and long-running export queries on `orders`.
2. Ensure all log snippets are wrapped as untrusted telemetry and scrubbed of credentials before display.

## Remediation
1. Execute `db_index_remediation` / connection pool cursor cleanup on `orders-service` and terminate leaked idle-in-transaction sessions.
2. Rotate any credentials exposed in raw log traces.
