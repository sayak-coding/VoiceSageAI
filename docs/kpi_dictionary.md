# KPI Dictionary

Every metric is defined once here and implemented once in the warehouse semantic layer
(`warehouse/marts`). Dashboards and APIs must read these definitions, never re-derive them.

| # | KPI | Definition / Formula | Grain | Source | Good direction | Caveats |
|---|---|---|---|---|---|---|
| 1 | **Avg Rating** | Mean of `feedback.rating` (non-null) | feedback item | feedback | Up | Rating is optional; compare only within the same source |
| 2 | **CSAT** | % of tickets with `csat_score` >= 4 over tickets with a non-null score | ticket | support_tickets | Up | Survey response bias; report response rate alongside |
| 3 | **NPS (proxy)** | %Promoters (9-10) minus %Detractors (0-6) from `nps_score` | feedback item | feedback | Up | Only survey feedback carries NPS |
| 4 | **Negative Sentiment Rate** | % of feedback items classified negative by the sentiment model | feedback item | NLP output | Down | Model-dependent; track with model version. Computed since Phase 3 as `negative_sentiment_rate` in `kpi_monthly` |
| 5 | **Theme Prevalence** | % of feedback items assigned to a theme | theme x period | NLP output | context | Each item has one primary theme, so monthly shares sum to 100%. Computed since Phase 3 in `theme_monthly` |
| 6 | **Repeat Purchase Rate (90d)** | % of customers with >=1 further delivered order within 90 days of a delivered order | customer | orders | Up | Implemented at order grain: each delivered order counts once if the same customer has another delivered order within 90 days; orders in the last 90 days of data are excluded (right-censored) |
| 7 | **Avg Resolution Time** | Mean hours from `created_ts` to `resolved_ts` for resolved tickets | ticket | support_tickets | Down | Exclude open tickets; also report median |
| 8 | **Reopen Rate** | % of resolved tickets with `reopened_flag` = true | ticket | support_tickets | Down | |
| 9 | **On-Time Delivery Rate** | % of delivered orders with `delivered_date <= promised_date` | order | deliveries | Up | |
| 10 | **Return Rate** | % of delivered orders with `return_flag` = true | order | deliveries | Down | |
| 11 | **Net Revenue** | Sum of `order_value - discount` for non-cancelled, non-returned orders | order | orders | Up | Refunds from deliveries applied separately |
| 12 | **Revenue at Risk** | For a theme/segment: net revenue of customers who gave negative feedback on that theme, multiplied by the measured repeat-rate gap between negative and non-negative customers | theme x segment | integrated mart | Down | An association-based estimate, not a causal one; always show the method and confidence |
| 13 | **Priority Score** | `prevalence_pct x negative_rate x revenue_at_risk_norm x fixability`, each component normalised 0-1 | theme x segment | integrated mart | Rank | `fixability` is an expert-assigned weight (1-3), documented per theme |

## Metric rules
- Time basis: calendar weeks and months in IST.
- Minimum cell size: do not display rates for segments with fewer than 30 observations.
- Every KPI view shows the period, the sample size and the data freshness timestamp.
