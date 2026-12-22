---
doc_id: RB-AUTH-02
source_type: runbook
service: auth-service
version: v3.0.2
alert_type: deploy_regression
title: Auth Service CrashLoopBackOff & Invalid JWT_ISSUER_URI Recovery
---
## Symptoms
100% HTTP 503 Service Unavailable responses, zero active request throughput (`request_rps == 0`), and `ConfigurationException: Invalid JWT_ISSUER_URI` immediately following release `v3.0.2`.

## Diagnostic Verification
1. Confirm `DEPLOY-302` (`v3.0.2`) was deployed immediately prior to the 503 outage via `list_deploys`.
2. Check `query_logs` for `ConfigurationException` referencing malformed `JWT_ISSUER_URI` (`htp://auth.internal`).

## Remediation
1. Do not attempt scale-out; pods fail readiness probes due to bad configuration.
2. Request named human approval and execute `rollback` to last known-good version `v3.0.1`.
