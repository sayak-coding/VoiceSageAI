# Phase 2: KPI Layer, Segments and Issue Scan

## 1. Headline KPIs (all time and last six months)

| kpi | unit | better | all_time | 2025-07 | 2025-08 | 2025-09 | 2025-10 | 2025-11 | 2025-12 |
|---|---|---|---|---|---|---|---|---|---|
| Average rating | stars | up | 4.0 | 4.0 | 3.9 | 3.9 | 3.9 | 3.9 | 3.9 |
| CSAT (% scoring 4 or 5) | percent | up | 58.2 | 51.0 | 54.6 | 49.8 | 44.4 | 45.5 | 52.2 |
| NPS (proxy) | points | up | 14.8 | 7.0 | 7.9 | 10.6 | 8.2 | 15.5 | 9.3 |
| Repeat purchase within 90 days | percent | up | 65.2 | 65.8 | 65.8 | 69.0 | 69.1 |  |  |
| Average resolution time | hours | down | 65.8 | 88.5 | 78.3 | 116.2 | 112.2 | 103.0 | 78.6 |
| Reopen rate | percent | down | 7.2 | 9.4 | 8.2 | 9.9 | 10.8 | 10.1 | 8.6 |
| On-time delivery rate | percent | up | 91.6 | 91.9 | 91.5 | 91.3 | 92.3 | 92.2 | 92.0 |
| Return rate | percent | down | 12.0 | 11.0 | 11.6 | 11.5 | 11.2 | 12.2 | 11.2 |
| Net revenue | INR | up | 141,994,820 | 7,313,954 | 7,443,695 | 7,703,523 | 9,473,147 | 9,907,900 | 7,639,599 |


## 2. Where the KPIs differ (all-time, by dimension)

**on_time_delivery by region**

| member | value | n |
|---|---|---|
| East | 89.1 | 10876 |
| Central | 90.99 | 8904 |
| West | 92.02 | 19900 |
| North | 92.08 | 18469 |
| South | 92.34 | 18476 |


**return_rate by courier**

| member | value | n |
|---|---|---|
| InStore Pickup | 10.36 | 5890 |
| AaravExpress | 11.76 | 12420 |
| NorthStar Cargo | 11.87 | 14154 |
| RapidRoute | 12.14 | 8084 |
| TrueCourier | 12.25 | 20738 |
| CityHop | 12.47 | 14878 |
| Unknown | 13.45 | 461 |


**avg_rating by category**

| member | value | n |
|---|---|---|
| Fashion | 3.82 | 2370 |
| Unknown | 3.95 | 4349 |
| Grocery | 4.04 | 2291 |
| Beauty & Personal Care | 4.06 | 1269 |
| Home & Kitchen | 4.06 | 1723 |
| Electronics | 4.07 | 1249 |


**avg_resolution_hours by issue_category**

| member | value | n |
|---|---|---|
| Other | 18.73 | 836 |
| Payment | 19.37 | 414 |
| Delivery | 29.29 | 2657 |
| Pricing | 32.51 | 370 |
| App/Website | 38.4 | 252 |
| Product Quality | 46.04 | 1894 |
| Refund/Return | 214.69 | 1424 |


**csat by region**

| member | value | n |
|---|---|---|
| Central | 55.24 | 487 |
| North | 57.76 | 973 |
| South | 57.8 | 1102 |
| West | 58.46 | 1081 |
| East | 61.09 | 645 |


## 3. Customer segments

**RFM segments** (recency, frequency, monetary quintiles):

| rfm_segment | customers | avg_orders | avg_order_value | net_revenue | discount_rate | return_rate | late_rate | recency_days | tickets_per_customer | revenue_share_pct |
|---|---|---|---|---|---|---|---|---|---|---|
| Champions | 2952 | 8.57 | 2,509.79 | 50,390,591.58 | 0.04 | 0.09 | 0.08 | 34.42 | 0.73 | 35.49 |
| At risk | 3544 | 4.99 | 2,266.01 | 31,758,131.21 | 0.05 | 0.13 | 0.09 | 386.63 | 0.51 | 22.37 |
| Loyal | 2461 | 6.58 | 1,773.43 | 22,766,294.4 | 0.05 | 0.13 | 0.08 | 95.27 | 0.67 | 16.03 |
| Potential loyalists | 2712 | 2.63 | 2,499.65 | 15,062,237.24 | 0.05 | 0.12 | 0.08 | 38.38 | 0.28 | 10.61 |
| Hibernating | 3898 | 1.4 | 2,547.04 | 11,096,982.51 | 0.05 | 0.17 | 0.12 | 452.26 | 0.25 | 7.82 |
| Needs attention | 2831 | 1.78 | 2,582.89 | 10,467,600.03 | 0.05 | 0.16 | 0.09 | 122.1 | 0.27 | 7.37 |
| New customers | 207 | 1 | 2,974.29 | 452,983.03 | 0.06 | 0.2 | 0.08 | 28.67 | 0.16 | 0.32 |


**Behavioural clusters** (k-means on order frequency, basket size, discount use, returns, category mix):

| cluster_label | customers | avg_orders | avg_order_value | net_revenue | discount_rate | return_rate | late_rate | recency_days | tickets_per_customer | revenue_share_pct |
|---|---|---|---|---|---|---|---|---|---|---|
| Tech buyers | 4398 | 3.66 | 4,458.92 | 56,729,350.77 | 0.03 | 0.11 | 0.09 | 201.92 | 0.36 | 39.95 |
| Home makers | 5448 | 5.71 | 1,939.34 | 46,959,245.86 | 0.05 | 0.1 | 0.08 | 192.86 | 0.5 | 33.07 |
| Fashion shoppers | 5705 | 3.98 | 2,025.28 | 32,931,418.8 | 0.05 | 0.21 | 0.1 | 211.5 | 0.53 | 23.19 |
| Beauty buyers | 1729 | 2.52 | 1,243.26 | 4,329,060.09 | 0.06 | 0.12 | 0.1 | 241.98 | 0.27 | 3.05 |
| Grocery stockers | 1325 | 2.06 | 422.35 | 1,045,744.48 | 0.07 | 0.09 | 0.12 | 272.6 | 0.26 | 0.74 |


Elbow (inertia by k):

| k | inertia |
|---|---|
| 2 | 145,252.2 |
| 3 | 123,197.1 |
| 4 | 102,880.1 |
| 5 | 83,760.6 |
| 6 | 76,334.7 |
| 7 | 69,573.1 |
| 8 | 65,983 |


Recovery of the hidden customer archetypes (18,605 customers): adjusted Rand index **0.166**, purity **0.46**. Share of each archetype found in its single best cluster:

| archetype | share_in_best_cluster |
|---|---|
| fashion_loyalist | 0.75 |
| home_maker | 0.63 |
| occasional_browser | 0.31 |
| premium_tech | 0.75 |
| value_seeker | 0.37 |


## 4. Issue scan: months where a KPI was unusually bad for its own history

14 episodes found (robust z >= 3 against the series' own median).

| kpi | dimension | member | start | end | months | baseline | worst | peak_z |
|---|---|---|---|---|---|---|---|---|
| avg_resolution_hours | overall | All | 2025-06 | 2025-12 | 7 | 41.85 | 116.25 | 12.8 |
| avg_resolution_hours | contact_channel | Phone | 2025-09 | 2025-11 | 3 | 44.14 | 130.66 | 7.9 |
| avg_resolution_hours | region | West | 2025-06 | 2025-07 | 2 | 42.38 | 133.35 | 6.6 |
| avg_resolution_hours | region | Central | 2025-09 | 2025-10 | 2 | 56.13 | 239.59 | 6.6 |
| avg_resolution_hours | contact_channel | Chat | 2025-06 | 2025-11 | 6 | 44.3 | 120.71 | 6.1 |
| avg_resolution_hours | region | South | 2025-09 | 2025-11 | 3 | 43.33 | 109.61 | 5.2 |
| avg_resolution_hours | contact_channel | Email | 2025-09 | 2025-12 | 4 | 44.69 | 113.01 | 5.1 |
| avg_resolution_hours | contact_channel | Phone | 2025-06 | 2025-07 | 2 | 44.14 | 96.48 | 4.8 |
| avg_resolution_hours | region | West | 2025-09 | 2025-11 | 3 | 42.38 | 108.6 | 4.8 |
| on_time_delivery | region | East | 2025-03 | 2025-06 | 4 | 90.5 | 79.87 | 4.7 |
| avg_resolution_hours | region | South | 2025-06 | 2025-07 | 2 | 43.33 | 101.9 | 4.6 |
| avg_rating | category | Grocery | 2025-02 | 2025-03 | 2 | 4.11 | 3.63 | 4.1 |
| return_rate | region | South | 2025-01 | 2025-02 | 2 | 11.87 | 17.29 | 4 |
| avg_resolution_hours | region | North | 2025-10 | 2025-11 | 2 | 47 | 115.01 | 3.8 |


### Scored against the planted issues

Recovered **4 of 9** planted issues that have a single-dimension signature. 14 of 14 episodes overlap in time a planted issue known to disturb that KPI (any slice); 0 are unexplained candidates for investigation, or noise.

| issue | theme | window | expected | found | episode |
|---|---|---|---|---|---|
| P01 | delivery_delay | 2025-03..2025-06 | on_time_delivery/region=East | True | on_time_delivery 2025-03..2025-06 (z=4.7) |
| P02 | refund_delay | 2025-05..2025-12 | avg_resolution_hours/issue_category=Refund/Return; avg_resolution_hours/overall=All | True | avg_resolution_hours 2025-06..2025-12 (z=12.8) |
| P03 | poor_quality | 2024-09..2024-12 | avg_rating/category=Electronics | False |  |
| P04 | app_crash | 2025-08..2025-09 | avg_rating/channel=App | False |  |
| P05 | size_fit | 2024-01..2025-12 | chronic / combination only |  |  |
| P06 | payment_failure | 2024-11..2024-11 | avg_rating/channel=Website | False |  |
| P07 | stale_expired | 2025-01..2025-02 | avg_rating/category=Grocery | True | avg_rating 2025-02..2025-03 (z=4.1) |
| P08 | unresponsive_support | 2025-09..2025-12 | avg_resolution_hours/region=Central; csat/region=Central | True | avg_resolution_hours 2025-09..2025-10 (z=6.6) |
| P09 | hidden_charges | 2024-06..2024-08 | avg_rating/channel=Marketplace | False |  |
| P10 | damaged_packaging | 2024-11..2025-01 | avg_rating/category=Home & Kitchen | False |  |

