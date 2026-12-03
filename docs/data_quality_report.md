# Data-Quality Report: run `default_seed42`

_Engine: duckdb | landed: 2026-10-23T19:04:15+00:00_

## 1. Row reconciliation (nothing is dropped silently)

| table | input_rows | clean_rows | quarantined_rows | balanced |
|---|---|---|---|---|
| customers | 20120 | 20000 | 120 | True |
| products | 532 | 532 | 0 | True |
| orders | 82201 | 81064 | 1137 | True |
| order_items | 135465 | 132805 | 2660 | True |
| deliveries | 78320 | 77549 | 771 | True |
| support_tickets | 8230 | 8181 | 49 | True |
| feedback | 18618 | 17884 | 734 | True |


## 2. Contract pass rate (rows with zero violations)

| table | raw | clean |
|---|---|---|
| customers | 0.95 | 1 |
| products | 0.97 | 1 |
| orders | 0.94 | 1 |
| order_items | 0.98 | 1 |
| deliveries | 0.97 | 1 |
| support_tickets | 0.96 | 1 |
| feedback | 0.93 | 1 |


## 3. Quarantined rows by reason

| table | dq_rule | rows |
|---|---|---|
| customers | duplicate_row | 120 |
| deliveries | cascade_parent_quarantined | 459 |
| deliveries | duplicate_row | 312 |
| feedback | duplicate_row | 288 |
| feedback | empty_text | 103 |
| feedback | future_date | 34 |
| feedback | invalid_date | 1 |
| feedback | near_duplicate | 215 |
| feedback | spam_review | 93 |
| order_items | cascade_parent_quarantined | 778 |
| order_items | duplicate_row | 808 |
| order_items | orphan_foreign_key | 535 |
| order_items | range_violation | 539 |
| orders | duplicate_row | 652 |
| orders | future_date | 160 |
| orders | orphan_foreign_key | 325 |
| support_tickets | duplicate_row | 49 |


## 4. Audit trail: every repair, null-out, mask and rejection

| rule | action | events |
|---|---|---|
| cascade_parent_quarantined | nulled | 144 |
| cascade_parent_quarantined | quarantined | 1238 |
| category_format | repaired | 3165 |
| date_format | repaired | 2267 |
| duplicate_primary_key | quarantined | 3 |
| duplicate_row | quarantined | 2229 |
| empty_text | quarantined | 103 |
| future_date | quarantined | 194 |
| id_format | repaired | 151 |
| inconsistent_timestamps | repaired | 127 |
| invalid_category | nulled | 406 |
| invalid_category | repaired | 326 |
| invalid_date | quarantined | 1 |
| missing_required | repaired | 1166 |
| mojibake | repaired | 12 |
| near_duplicate | quarantined | 215 |
| orphan_foreign_key | nulled | 145 |
| orphan_foreign_key | quarantined | 865 |
| pii_email | masked | 118 |
| pii_phone | masked | 273 |
| range_violation | nulled | 388 |
| range_violation | quarantined | 539 |
| range_violation | repaired | 604 |
| spam_review | quarantined | 93 |
| whitespace | repaired | 273 |


## 5. Scored against the injected-defect answer key

- Effective injected defects: **13,310**
- Micro recall: **100.00%**
- False-positive rows (actions on rows with no injected defect): **0**
- Personal data left in clean free text: **0**
- Tickets with resolved before created after cleaning: **0.00%**

| defect_type | effective | detected | recall | repair_accuracy | repairs_checked |
|---|---|---|---|---|---|
| category_format | 3053 | 3053 | 1.0000 | 1.0000 | 3037 |
| date_format | 2263 | 2263 | 1.0000 | 1.0000 | 2252 |
| duplicate_row | 2229 | 2229 | 1.0000 |  | <NA> |
| empty_text | 102 | 102 | 1.0000 |  | <NA> |
| future_date | 195 | 195 | 1.0000 |  | <NA> |
| id_format | 150 | 150 | 1.0000 | 1.0000 | 147 |
| inconsistent_timestamps | 127 | 127 | 1.0000 |  | <NA> |
| invalid_category | 514 | 514 | 1.0000 |  | <NA> |
| missing_required | 1166 | 1166 | 1.0000 |  | <NA> |
| mojibake | 12 | 12 | 1.0000 | 1.0000 | 12 |
| near_duplicate | 216 | 216 | 1.0000 |  | <NA> |
| orphan_foreign_key | 1009 | 1009 | 1.0000 |  | <NA> |
| pii_email | 116 | 116 | 1.0000 |  | <NA> |
| pii_phone | 272 | 272 | 1.0000 |  | <NA> |
| range_violation | 1524 | 1524 | 1.0000 |  | <NA> |
| spam_review | 93 | 93 | 1.0000 |  | <NA> |
| whitespace | 269 | 269 | 1.0000 | 1.0000 | 269 |

## 6. Warehouse data tests: 70/70 passed

All tests passed.

Warehouse row counts:

| table | rows |
|---|---|
| dim_channel | 5 |
| dim_courier | 8 |
| dim_customer | 20001 |
| dim_date | 922 |
| dim_kpi | 9 |
| dim_language | 4 |
| dim_product | 533 |
| dim_region | 6 |
| dim_source | 4 |
| dim_theme | 24 |
| fact_feedback | 17884 |
| fact_order_items | 132805 |
| fact_orders | 81064 |
| fact_tickets | 8181 |
