---
doc_id: PM-PAY-02
source_type: postmortem
service: payments-api
version: v2.1.1
alert_type: deploy_regression
title: Postmortem PM-PAY-02 - Checkout Discount Parser NullPointerException
---
## Incident Summary
Release `v2.1.1` introduced an unhandled null promo-code object in `CheckoutDiscountParser.applyPromo`, causing 42% of `/api/v2/checkout` requests to fail with HTTP 500.

## Root Cause
Missing null-guard on optional promotional payload fields in release `DEPLOY-211`.

## Verified Resolution
Rolled back `payments-api` from `v2.1.1` to `v2.1.0` after SRE lead approval, immediately eliminating HTTP 500 errors.
