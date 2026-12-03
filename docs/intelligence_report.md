# Phase 4: Integrated Customer Intelligence

Built from 17,884 feedback rows joined to customer, order and NLP output; data to 2025-12-31.

## 1. Priority list

Priority score = revenue at risk x negative rate x fixability/3, scaled so the top theme is 100.

| rank | label | issue_category | priority_score | rar_annual | prevalence_90d | momentum | fixability |
|---|---|---|---|---|---|---|---|
| 1 | Slow refund | Refund/Return | 100 | 353,852 | 7.36 | 1.04 | 3 |
| 2 | Late delivery | Delivery | 40.7 | 171,644 | 3.87 | 0.91 | 3 |
| 3 | Size or fit problem | Product Quality | 30.2 | 194,246 | 3.31 | 1.31 | 2 |
| 4 | Poor product quality | Product Quality | 27.3 | 142,618 | 2.07 | 1.11 | 2 |
| 5 | Damaged on arrival | Delivery | 20.7 | 74,219 | 1.27 | 0.88 | 3 |
| 6 | Not as described | Product Quality | 14.5 | 80,051 | 0.8 | 0.65 | 2 |
| 7 | Wrong item delivered | Delivery | 14.5 | 49,668 | 1.06 | 0.92 | 3 |
| 8 | Support not responding | Customer Service | 14.2 | 72,104 | 1.6 | 1.38 | 2 |
| 9 | App crashes or freezes | App/Website | 11.4 | 80,656 | 0.15 | 0.06 | 2 |
| 10 | Charged twice | Payment | 6.7 | 25,159 | 0.5 | 1.3 | 3 |
| 11 | Return pickup problem | Refund/Return | 6 | 33,399 | 0.77 | 0.91 | 2 |
| 12 | Price mismatch | Pricing | 4.5 | 22,029 | 0.98 | 1.63 | 3 |
| 13 | Stale or expired goods | Product Quality | 2.3 | 7,812 | 0.59 | 1.87 | 3 |
| 14 | Hidden charges | Pricing | 1.9 | 7,824 | 0.21 | 0.84 | 3 |
| 15 | Payment failure | Payment | 1.3 | 9,797 | 0.38 | 0.84 | 2 |
| 16 | Rude or unhelpful agent | Customer Service | 1.1 | 13,178 | 0.38 | 1.22 | 1 |
| 17 | Checkout or coupon bug | App/Website | 0.6 | 5,102 | 0.33 | 1.32 | 2 |


## 2. Revenue at risk (annual run-rate, INR)

Retention gap = how much less likely a customer is to buy again within 90 days after voicing the theme, versus customers whose feedback was not negative, standardised over region, channel and loyalty tier. Interval: bootstrap, 95%.

| theme | n_treated | treated_rate | reference_rate | gap | ci_low | ci_high | orders_per_month | rar_annual | rar_low | rar_high |
|---|---|---|---|---|---|---|---|---|---|---|
| delivery_delay | 398 | 0.48 | 0.68 | 0.18 | 0.13 | 0.23 | 34.8 | 171,644 | 121,632 | 216,748 |
| damaged_packaging | 189 | 0.36 | 0.68 | 0.28 | 0.21 | 0.35 | 11.3 | 74,219 | 56,608 | 92,068 |
| wrong_item | 133 | 0.45 | 0.68 | 0.19 | 0.1 | 0.26 | 9.7 | 49,668 | 25,580 | 68,134 |
| poor_quality | 290 | 0.33 | 0.68 | 0.29 | 0.25 | 0.34 | 17.5 | 142,618 | 119,946 | 167,436 |
| not_as_described | 156 | 0.42 | 0.68 | 0.23 | 0.15 | 0.3 | 9 | 80,051 | 53,344 | 105,321 |
| size_fit | 330 | 0.43 | 0.68 | 0.22 | 0.17 | 0.27 | 26.8 | 194,246 | 149,660 | 240,618 |
| stale_expired | 104 | 0.38 | 0.68 | 0.22 | 0.14 | 0.3 | 3.8 | 7,812 | 4,971 | 10,555 |
| refund_delay | 293 | 0.39 | 0.68 | 0.22 | 0.15 | 0.27 | 54.5 | 353,852 | 251,978 | 437,353 |
| return_pickup_issue | 110 | 0.41 | 0.68 | 0.21 | 0.12 | 0.29 | 7.5 | 33,399 | 18,823 | 45,290 |
| payment_failure | 84 | 0.54 | 0.68 | 0.12 | 0.03 | 0.22 | 3.5 | 9,797 | 2,337 | 17,304 |
| double_charge | 45 | 0.42 | 0.68 | 0.25 | 0.12 | 0.39 | 3.8 | 25,159 | 12,529 | 39,103 |
| price_discrepancy | 70 | 0.51 | 0.68 | 0.14 | 0.02 | 0.25 | 5.7 | 22,029 | 2,546 | 40,093 |
| hidden_charges | 62 | 0.44 | 0.68 | 0.21 | 0.1 | 0.35 | 2 | 7,824 | 3,632 | 12,809 |
| app_crash | 76 | 0.41 | 0.68 | 0.24 | 0.15 | 0.34 | 9.7 | 80,656 | 49,739 | 115,242 |
| checkout_bug | 33 | 0.48 | 0.68 | 0.19 | 0.04 | 0.34 | 2.7 | 5,102 | 1,129 | 9,309 |
| unresponsive_support | 69 | 0.29 | 0.68 | 0.34 | 0.25 | 0.45 | 7.7 | 72,104 | 51,919 | 93,358 |
| rude_support | 30 | 0.37 | 0.68 | 0.28 | 0.11 | 0.46 | 2.8 | 13,178 | 5,036 | 21,614 |


Validation: the measured gap ranks the 17 themes like the generator's true penalty does (Spearman 0.624).

Revenue at risk by RFM segment (all themes):

| segment | rar_annual |
|---|---|
| Champions | 405,672 |
| Needs attention | 326,489 |
| Loyal | 294,530 |
| Potential loyalists | 288,665 |
| New customers | 13,034 |
| At risk | 8,607 |
| Hibernating | 3,533 |
| Unsegmented | 2,828 |


## 3. Emerging issues (Poisson surge alerts)

Against the planted issues: **9/9** non-chronic issues alerted, median lag **16.0 days** from the true start. 93 alerts in total, 16 matching no planted issue (0.0109 per theme-slice-year over 731 series).

| issue | theme | start | end | chronic | detected | alert_date | lag_days | where |
|---|---|---|---|---|---|---|---|---|
| P01 | delivery_delay | 2025-03-01 | 2025-06-30 | False | True | 2025-04-06 | 36 | region+channel=East+App |
| P02 | refund_delay | 2025-05-15 | 2025-12-31 | False | True | 2025-05-18 | 3 | overall=All |
| P03 | poor_quality | 2024-09-01 | 2024-12-15 | False | True | 2024-10-06 | 35 | category=Electronics |
| P04 | app_crash | 2025-08-01 | 2025-09-15 | False | True | 2025-08-10 | 9 | overall=All |
| P05 | size_fit | 2024-01-01 | 2025-12-31 | True | None | 2025-12-07 | 706 | region=East |
| P06 | payment_failure | 2024-11-01 | 2024-11-30 | False | True | 2024-11-10 | 9 | overall=All |
| P07 | stale_expired | 2025-01-10 | 2025-02-28 | False | True | 2025-01-26 | 16 | overall=All |
| P08 | unresponsive_support | 2025-09-01 | 2025-12-31 | False | True | 2025-09-21 | 20 | region+channel=Central+App |
| P09 | hidden_charges | 2024-06-01 | 2024-08-31 | False | True | 2024-06-09 | 8 | overall=All |
| P10 | damaged_packaging | 2024-11-01 | 2025-01-31 | False | True | 2025-01-12 | 72 | region+channel=West+App |


Most recent alerts (urgent flag in section 4 needs at least 8 events in the window):

| theme | dimension | member | first_hot_week | alert_date | observed | expected | window | min_p |
|---|---|---|---|---|---|---|---|---|
| refund_delay | region+channel | West+Marketplace | 2025-12-22 | 2025-12-28 | 4 | 0.2 | 4 weeks | 5.5e-05 |
| size_fit | region+channel | East+App | 2025-12-08 | 2025-12-14 | 7 | 0.7 | 4 weeks | 7.3e-06 |
| wrong_item | category | Fashion | 2025-12-01 | 2025-12-07 | 6 | 0.6 | 4 weeks | 3.2e-05 |
| wrong_item | channel+category | App+Fashion | 2025-12-01 | 2025-12-07 | 4 | 0.2 | 4 weeks | 3.1e-05 |
| size_fit | region | East | 2025-12-01 | 2025-12-07 | 14 | 2.7 | 4 weeks | 1.2e-06 |
| delivery_delay | region+category | South+Fashion | 2025-11-24 | 2025-11-30 | 8 | 0.8 | 4 weeks | 9.5e-07 |
| price_discrepancy | region+channel | Central+App | 2025-11-17 | 2025-11-23 | 4 | 0.1 | 4 weeks | 1.9e-06 |
| price_discrepancy | region | Central | 2025-11-17 | 2025-11-23 | 5 | 0.1 | 4 weeks | 4.5e-08 |
| unresponsive_support | region | Central | 2025-09-29 | 2025-10-05 | 8 | 0.9 | 4 weeks | 6.3e-06 |
| unresponsive_support | overall | All | 2025-09-15 | 2025-09-28 | 19 | 6.6 | 4 weeks | 6.3e-05 |
| app_crash | region+channel | West+App | 2025-09-22 | 2025-09-28 | 11 | 2.6 | 4 weeks | 7.5e-05 |
| unresponsive_support | region+channel | Central+App | 2025-09-15 | 2025-09-21 | 7 | 0.3 | 4 weeks | 1.8e-08 |
| app_crash | channel+category | App+Beauty & Personal Care | 2025-09-08 | 2025-09-14 | 7 | 0.5 | 4 weeks | 1.8e-06 |
| app_crash | region | South | 2025-09-01 | 2025-09-14 | 9 | 1.4 | 4 weeks | 1.2e-06 |
| app_crash | channel+category | App+Grocery | 2025-09-08 | 2025-09-14 | 7 | 0.2 | 4 weeks | 1.2e-09 |


## 4. Recommendations

### 1. Slow refund (URGENT: active alert)

- **Owner:** Finance operations head
- **Action:** Shorten the refund payout cycle or communicate it clearly at return time; clear the backlog; give customers refund tracking.
- **Watch:** avg_resolution_hours
- **Evidence:** priority 100.0; revenue at risk INR 353,852 a year (range 251,978 to 437,353); 21.6 points lower 90-day repurchase; 7.36% of recent feedback; momentum 1.04x
- **Active alert:** region+channel=West+Marketplace since 2025-12-22
- **Customers say:**
  - [F0017500] Return kiye 10 din ho gaye, refund abhi tak nahi aaya.
  - [F0017515] i returned the item 10 days ago and the refund still has not come 😞
  - [F0013345] @InsightRetail वापसी के 7 दिन बाद भी रिफंड नहीं आया।

### 2. Late delivery (URGENT: active alert)

- **Owner:** Logistics head
- **Action:** Audit courier SLAs for the affected lanes; add buffer to promised dates; escalate or reroute the worst courier-region pairs.
- **Watch:** on_time_delivery
- **Evidence:** priority 40.7; revenue at risk INR 171,644 a year (range 121,632 to 216,748); 18.2 points lower 90-day repurchase; 3.87% of recent feedback; momentum 0.91x
- **Active alert:** region+category=South+Fashion since 2025-11-24
- **Customers say:**
  - [F0016950] Delivery was supposed to take 3 days but it took over a week
  - [F0017601] @InsightRetail Delivery ka time bola tha 3 din, aaya poore hafte baad.
  - [F0017854] डिलीवरी की तारीख निकल गई लेकिन पार्सल अब तक नहीं आया। कृपया इसे ठीक करें।

### 3. Size or fit problem (URGENT: active alert)

- **Owner:** Category head (Fashion)
- **Action:** Standardise size charts per brand; show fit guidance and real-customer fit feedback on the product page.
- **Watch:** return_rate
- **Evidence:** priority 30.2; revenue at risk INR 194,246 a year (range 149,660 to 240,618); 21.7 points lower 90-day repurchase; 3.31% of recent feedback; momentum 1.31x; hotspot category=Fashion (3.1x the average share)
- **Active alert:** region=East since 2025-12-01; region+channel=East+App since 2025-12-08
- **Customers say:**
  - [F0015255] size chart is wrong, the krta is at leeast one size smaller.
  - [F0017889] Size chart se kaafi chhota aata hai ye.
  - [F0011994] फिटिंग खराब है इसलिए वापस करना पड़ा।

### 4. Poor product quality

- **Owner:** Category and sourcing head
- **Action:** Quarantine the suspect batch or supplier; run incoming-quality checks on the affected sub-category; delist repeat offenders.
- **Watch:** avg_rating
- **Evidence:** priority 27.3; revenue at risk INR 142,618 a year (range 119,946 to 167,436); 29.2 points lower 90-day repurchase; 2.07% of recent feedback; momentum 1.11x
- **Customers say:**
  - [F0013947] Material is flimsy and the finishing is bad.
  - [F0015773] Build quality ekdum cheap hai, paison ki value nahi
  - [F0015839] बहुत खराब सेवा। सामान बहुत घटिया है, पैसे बर्बाद हुए।

### 5. Damaged on arrival

- **Owner:** Fulfilment head
- **Action:** Review packing standards for fragile categories at the hub concerned; add protective packaging; track damage claims per hub.
- **Watch:** return_rate
- **Evidence:** priority 20.7; revenue at risk INR 74,219 a year (range 56,608 to 92,068); 28.1 points lower 90-day repurchase; 1.27% of recent feedback; momentum 0.88x
- **Customers say:**
  - [F0015957] Transit mein saaman toot gaya, packing hi theek se nahi thi.
  - [F0017913] product got damaged in transit, no bubble wrap at all.
  - [F0017878] डिब्बा पूरी तरह पिचका हुआ था और अंदर का सामान खराब निकला।!!!

### 6. Not as described

- **Owner:** Catalogue head
- **Action:** Fix listing content (images, specifications, claims) for the products most often named; add a content review step before launch.
- **Watch:** avg_rating
- **Evidence:** priority 14.5; revenue at risk INR 80,051 a year (range 53,344 to 105,321); 22.8 points lower 90-day repurchase; 0.8% of recent feedback; momentum 0.65x
- **Customers say:**
  - [F0014175] Images mislead karti hain, asli product cheap lag raha hai
  - [F0014221] Misleading product images, the real thing looks cheap
  - [F0017297] ऐप पर दिखाए गए रंग से अलग रंग आया।

### 7. Wrong item delivered (URGENT: active alert)

- **Owner:** Fulfilment head
- **Action:** Add scan-to-pack verification at dispatch; audit the pick-pack stations with the most wrong-item reports.
- **Watch:** return_rate
- **Evidence:** priority 14.5; revenue at risk INR 49,668 a year (range 25,580 to 68,134); 19.0 points lower 90-day repurchase; 1.06% of recent feedback; momentum 0.92x
- **Active alert:** channel+category=App+Fashion since 2025-12-01; category=Fashion since 2025-12-01
- **Customers say:**
  - [F0016039] Received a different brand than what was listed!!!
  - [F0013377] order kiya tha t-shirt, bhej diya bilkul alag item. #insightretail 😞
  - [F0013631] मैंने kajal मँगाया था लेकिन बिल्कुल अलग सामान आ गया।

### 8. Support not responding (URGENT: active alert)

- **Owner:** Customer support head
- **Action:** Check staffing and queue backlog in the affected region or vendor; set first-response targets and alerts.
- **Watch:** csat
- **Evidence:** priority 14.2; revenue at risk INR 72,104 a year (range 51,919 to 93,358); 34.4 points lower 90-day repurchase; 1.6% of recent feedback; momentum 1.38x; hotspot region=Central (3.2x the average share)
- **Active alert:** region=Central since 2025-09-29
- **Customers say:**
  - [F0014504] Raised a ticket and nobody got back to me.
  - [F0017887] Ticket raise kiya par kisi ne wapas contact nahi kiya
  - [F0014420] कस्टमर सपोर्ट जवाब नहीं दे रहा, 8 दिन से इंतज़ार कर रहा हूँ। #CustomerService 👎

### 9. App crashes or freezes

- **Owner:** Engineering lead (mobile)
- **Action:** Triage crash reports for the current release by device and OS version; hotfix or roll back; add a staged rollout gate.
- **Watch:** avg_rating
- **Evidence:** priority 11.4; revenue at risk INR 80,656 a year (range 49,739 to 115,242); 23.7 points lower 90-day repurchase; 0.15% of recent feedback; momentum 0.06x
- **Customers say:**
  - [F0014377] The app keeps crashing every time I try to place an order
  - [F0012857] cart khulta hi nahi, app crash ho jata hai.
  - [F0014173] ऑर्डर करते ही ऐप बार-बार क्रैश हो जाता है।

### 10. Charged twice

- **Owner:** Payments and engineering lead
- **Action:** Add idempotency on payment requests; auto-reverse duplicate charges and notify the customer.
- **Watch:** csat
- **Evidence:** priority 6.7; revenue at risk INR 25,159 a year (range 12,529 to 39,103); 24.9 points lower 90-day repurchase; 0.5% of recent feedback; momentum 1.3x
- **Customers say:**
  - [F0013642] I was charged twice for the same order.
  - [F0015696] Ek hi order ke liye do baar paise kat gaye.
  - [F0013229] एक ही ऑर्डर के लिए दो बार पैसे कट गए।
