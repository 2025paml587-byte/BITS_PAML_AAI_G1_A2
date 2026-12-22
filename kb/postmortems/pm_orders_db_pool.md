---
doc_id: PM-ORD-04
source_type: postmortem
service: orders-service
version: v1.4.0
alert_type: db_slow
title: Postmortem PM-ORD-04 - Orders DB Pool Saturation from Missing Composite Index
---
## Incident Summary
`orders-service` `v1.4.0` experienced severe P95 latency (4800ms) and complete database connection pool exhaustion (`98/100` active connections) during peak order history lookups.

## Root Cause
Queries executing `SELECT * FROM orders WHERE customer_id = $1 ORDER BY created_at DESC` performed full sequential scans across 18M rows due to a missing composite index on `(customer_id, created_at DESC)`.

## Verified Resolution
Applied `db_index_remediation` (`CREATE INDEX CONCURRENTLY idx_orders_cust_created ON orders(customer_id, created_at DESC)`) and recycled saturated connection pool workers.
