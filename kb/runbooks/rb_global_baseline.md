---
doc_id: RB-GLOBAL-01
source_type: runbook
service: notifications-api
version: v1.2.0
title: Transient Latency Spike Triage SOP
---
## Symptoms
Brief (< 60s) latency jitter where current P95 latency is < 200ms and error rate is < 1%.

## Remediation
Classify as benign transient jitter and execute `no_op` (continue standard monitoring).
