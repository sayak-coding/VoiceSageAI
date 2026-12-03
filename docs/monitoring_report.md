# Monitoring report: run 20261023T204511Z

Overall status: **OK** (2026-10-23T20:45:54+00:00)

OK means within thresholds; INFO is context; WARN means look at it this week; ALERT means act before trusting the numbers.

| check | status | value | threshold | detail |
|---|---|---|---|---|
| source sync lag (days) | OK | 0 | 14 | newest orders 2025-12-31, tickets 2025-12-31, feedback 2025-12-31; behind: orders |
| data age (days) | INFO | 296 | not enforced | newest record 2025-12-31; wall-clock check is off for historic data |
| rows vs previous run | INFO | None | None | first run: no baseline yet |
| weekly feedback volume vs 12-week median (%) | OK | 34.3 | 40 | last full week 181 vs median 276 |
| quarantine rate customers (%) | OK | 0.6 | 5/10 | 120 of 20,120 rejected |
| quarantine rate products (%) | OK | 0.0 | 5/10 | 0 of 532 rejected |
| quarantine rate orders (%) | OK | 1.38 | 5/10 | 1,137 of 82,201 rejected |
| quarantine rate order_items (%) | OK | 1.96 | 5/10 | 2,660 of 135,465 rejected |
| quarantine rate deliveries (%) | OK | 0.98 | 5/10 | 771 of 78,320 rejected |
| quarantine rate support_tickets (%) | OK | 0.6 | 5/10 | 49 of 8,230 rejected |
| quarantine rate feedback (%) | OK | 3.94 | 5/10 | 734 of 18,618 rejected |
| language mix PSI | OK | 0.002 | 0.1/0.25 | last 90 days vs earlier |
| sentiment mix PSI | OK | 0.005 | 0.1/0.25 | last 90 days vs earlier |
| theme mix PSI (a real shift, not necessarily a model fault) | INFO | 0.097 | 0.1 | see surge alerts for which theme moved |
| low-confidence share rise (pts) | OK | 0.3 | 5 | 0.2% earlier, 0.5% recent |
| median text length ratio | OK | 1.03 | within 1.5x | recent vs earlier |
| unseen-word share rise (pts) | OK | 0.02 | 3 | 1.2% earlier, 1.2% recent |
| challenge-set sentiment accuracy | OK | 0.85 | >= 0.75 | independent hand-written regression test |
| warehouse data tests | OK | 87/87 | all pass |  |


Thresholds live in `contracts/monitoring.yaml`.
