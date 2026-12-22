---
doc_id: RB-SRCH-05
source_type: runbook
service: search-service
version: v4.1.0
alert_type: upstream_timeout
title: Search Service Upstream Elasticsearch 504 Timeout Runbook
---
## Symptoms
P95 latency > 2500ms with `UpstreamTimeoutException` and HTTP 504 timeouts from Elasticsearch nodes (`es-prod-*`), while `search-service` version `v4.1.0` (`DEPLOY-410`) has been `HEALTHY_BASELINE` for multiple days with no recent code changes.

## Diagnostic Verification
1. Verify via `list_deploys` that no deployment occurred within the past 24 hours (`DEPLOY-410` is `HEALTHY_BASELINE`).
2. Confirm `db_pool_active` is low (< 25) to rule out relational DB saturation.

## Remediation
1. **Do NOT rollback `search-service`** — code deployment is clean and rolling back will not resolve upstream search cluster GC pauses.
2. Activate `circuit_breaker` fallback mode to serve cached search responses until upstream Elasticsearch latency recovers.
