---
doc_id: PM-ORD-04
source_type: postmortem
service: orders-service
version: v1.4.0
title: Postmortem PM-ORD-04 - Orders DB Pool Saturation from Full Table Scans
---
## Root Cause
Unindexed queries filtering on `customer_id` and sorting by `created_at` caused sequential scans and exhausted the 100-connection pool.

## Verified Resolution
Apply `db_index_remediation` (`idx_orders_cust_created`) and recycle idle connections.
