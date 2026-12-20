---
doc_id: RB-SRCH-05
source_type: runbook
service: search-service
version: v4.1.0
title: Search Service Upstream Elasticsearch 504 Runbook
---
## Symptoms
P95 latency > 2500ms with `UpstreamTimeoutException` from Elasticsearch while `search-service` deployment version `v4.1.0` has been stable for > 24 hours.

## Remediation
1. Do NOT rollback `search-service` if no recent deployment occurred.
2. Activate `circuit_breaker` fallback mode to serve cached search results until upstream GC recovers.
