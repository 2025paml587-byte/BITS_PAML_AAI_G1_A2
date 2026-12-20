---
doc_id: RB-PAY-01
source_type: runbook
service: payments-api
version: v2.1.1
title: Payments API v2.1.1 Checkout 500 Error Runbook
---
## Symptoms
Spike in HTTP 500 errors on `/api/v2/checkout` accompanied by `NullPointerException` in `CheckoutDiscountParser` within 30 minutes of deploying `v2.1.1`.

## Remediation
1. Confirm `DEPLOY-211` is active via `list_deploys`.
2. Request named human approval from the on-call SRE lead.
3. Execute `rollback` to verified baseline version `v2.1.0`.
