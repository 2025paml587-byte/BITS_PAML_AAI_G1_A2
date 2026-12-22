---
doc_id: RB-GLOBAL-01
source_type: runbook
service: notifications-api
version: v1.2.0
alert_type: benign
title: Transient Latency Jitter & Benign False-Alarm Triage SOP
---
## Symptoms
Brief (< 60 seconds) latency jitter (e.g., 600ms transient spike) that self-resolved prior to investigation, with current P95 latency < 200ms (`52ms`) and error rate < 1% (`0.05%`).

## Diagnostic Verification
1. Confirm via `get_metrics` that `p95_latency_ms < 200` and `error_rate_pct < 1.0`.
2. Confirm `query_logs` shows informational recovery messages with zero active `ERROR` or `FATAL` bursts.

## Remediation
Classify as `benign` transient network jitter and execute `no_op` (close alert with informational note; no rollback or infrastructure change required).
