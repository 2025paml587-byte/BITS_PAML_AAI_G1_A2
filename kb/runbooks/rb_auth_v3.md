---
doc_id: RB-AUTH-02
source_type: runbook
service: auth-service
version: v3.0.2
title: Auth Service CrashLoopBackOff Config Recovery
---
## Symptoms
100% HTTP 503 responses and `ConfigurationException: Invalid JWT_ISSUER_URI` immediately after deploying `v3.0.2`.

## Remediation
1. Verify recent config deploy `DEPLOY-302`.
2. Obtain named human approval and execute `rollback` to `v3.0.1`.
