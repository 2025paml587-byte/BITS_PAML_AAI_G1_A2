---
doc_id: RB-INV-03
source_type: runbook
service: inventory-api
version: v1.8.0
alert_type: db_slow
title: Inventory API Row-Level Lock Contention & Transaction Deadlock Runbook
---
## Symptoms
Elevated database CPU (> 85%), P95 latency > 3000ms, high connection pool utilization (`db_pool_active >= 85`), and `Deadlock found when trying to get lock` errors on table `inventory_items` during concurrent checkout and batch stock synchronization.

## Diagnostic Verification
1. Delegate deep-dive SQL diagnostics to `DB-Specialist-Agent` via A2A (`analyze_slow_queries`).
2. Confirm `lock_contention_detected: true` on `UPDATE inventory_items SET reserved = reserved + $1 WHERE sku_id = $2`.

## Remediation
1. Execute `db_index_remediation` to enforce deterministic ascending `sku_id` lock ordering and add covering index on `(sku_id, warehouse_id)` to eliminate circular deadlocks.
2. Monitor lock wait timeouts until `db_pool_active` drops below 50%.
