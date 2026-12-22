---
doc_id: PM-AUTH-01
source_type: postmortem
service: auth-service
version: v3.0.2
alert_type: deploy_regression
title: Postmortem PM-AUTH-01 - Auth Service Outage from Malformed OIDC Issuer URI
---
## Incident Summary
All authentication requests failed with HTTP 503 (`error_rate_pct = 100%`) immediately following a configuration rollout on `auth-service`.

## Root Cause
A typo in `JWT_ISSUER_URI` (`htp://` instead of `https://`) caused startup validation `ConfigurationException` and container `CrashLoopBackOff`.

## Verified Resolution
Immediate `rollback` to the prior release restored 100% availability within 90 seconds. Added CI schema validation for OIDC URLs.
