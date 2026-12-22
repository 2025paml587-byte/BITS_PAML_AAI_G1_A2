---
doc_id: RB-BILL-01
source_type: runbook
service: billing-worker
version: v2.0.0
alert_type: resource_spike
title: Billing Worker OOMKilled & Unbounded Memory Growth Runbook
---
## Symptoms
Container `OOMKilled` restarts occurring roughly every 15 minutes with RSS memory climbing linearly toward the 4096MB container limit (`memory_mb >= 4000`) and fatal logs referencing `PdfInvoiceCache` after deploying `v2.0.0`.

## Diagnostic Verification
1. Check `list_deploys` for `billing-worker` to verify `DEPLOY-200` (`v2.0.0`) introduced `PdfInvoiceCache`.
2. Verify memory saturation in `get_metrics` (`memory_mb` > 3900MB) alongside elevated error rates.

## Remediation
1. Do not scale out replicas (new pods will also leak and OOM every 15 minutes).
2. Request named human approval and execute `rollback` to `v1.9.4`.
