---
doc_id: RB-PAY-01
source_type: runbook
service: payments-api
version: v2.1.1
alert_type: deploy_regression
title: Payments API v2.1.1 Checkout HTTP 500 Error Runbook
---
## Symptoms
Spike in HTTP 500 errors (> 10%) on `/api/v2/checkout` accompanied by `NullPointerException` in `CheckoutDiscountParser.applyPromo` within 30 minutes of deploying `v2.1.1`.

## Diagnostic Verification
1. Inspect recent deployments via `list_deploys` for `payments-api` to confirm `DEPLOY-211` (`v2.1.1`) is currently `ACTIVE`.
2. Confirm metrics via `get_metrics` show elevated `error_rate_pct` (~42%) while `db_pool_active` remains normal (< 30/100), ruling out database saturation.

## Remediation
1. Propose `rollback` to the verified baseline release `v2.1.0` (`DEPLOY-210`).
2. Obtain explicit named human approval (`approved_by`) from the Checkout Core SRE on-call engineer before executing `rollback`.
