---
doc_id: PM-BILL-03
source_type: postmortem
service: billing-worker
version: v2.0.0
alert_type: resource_spike
title: Postmortem PM-BILL-03 - Unbounded In-Memory PDF Cache OOM Regression
---
## Incident Summary
`billing-worker` `v2.0.0` suffered recurring `OOMKilled` container crashes every 15 minutes as RSS memory grew linearly to 4096MB.

## Root Cause
`PdfInvoiceCache` stored rendered invoice binaries in an unbounded dictionary without LRU eviction or TTL limits.

## Verified Resolution
Rolled back `billing-worker` to `v1.9.4` (`DEPLOY-200` reverted) to restore bounded memory footprint.
