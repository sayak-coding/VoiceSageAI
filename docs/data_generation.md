# Synthetic Data Engine

VoiceSageAI is built and validated against a synthetic world of **InsightRetail India**, a multi-category
retailer (Electronics, Fashion, Grocery, Home & Kitchen, Beauty & Personal Care). The generator is a product
asset in its own right: it produces demo data on demand, and, because it knows the truth, it lets every
downstream layer be *scored* instead of eyeballed.

## Why synthetic, and why it is designed this way
Real customer-voice data with orders, deliveries, tickets, revenue and text in one place is not publicly
available. So the world is simulated causally, then **issues are planted deliberately** and the analytics are
judged on whether they recover them.

```
 planted issues (contracts/planted_issues.yaml)  +  theme taxonomy (contracts/theme_taxonomy.yaml)
                              |
 customers (5 latent archetypes, region, tier, language) --> orders (seasonality, channel, payment)
                              |
        deliveries --> returns --> support tickets          each stage can raise INCIDENTS
                              |
              latent EXPERIENCE score  (incidents lower it)
              /               |                  \
   feedback volume      sentiment + theme       repeat-purchase / churn
   (talkativeness)      + rating / NPS          (bad experience -> lower reorder)
                              |
        multilingual text (English, Hinglish, Hindi) with noise, sarcasm, mixed themes
```

## Planted issues (answer key)
| ID | Theme | Scope | Window | Story |
|---|---|---|---|---|
| P01 | delivery_delay | Fashion, East | Mar-Jun 2025 | Courier capacity crunch; fixed by July |
| P02 | refund_delay | all | from 15 May 2025 | Refund policy change to 7-10 day batch |
| P03 | poor_quality | Electronics / Earphones & Speakers | Sep-mid Dec 2024 | Defective supplier batch |
| P04 | app_crash | App channel | Aug-mid Sep 2025 | Release 4.2 crashes on checkout |
| P05 | size_fit | Fashion / Ethnic Wear | whole period | Chronic size-chart problem |
| P06 | payment_failure | Website | Nov 2024 | Festive gateway overload |
| P07 | stale_expired | Grocery, South | Jan-Feb 2025 | Cold-chain failure |
| P08 | unresponsive_support | Central | Sep-Dec 2025 | Support vendor understaffed |
| P09 | hidden_charges | Marketplace | Jun-Aug 2024 | Shipping fee shown only at last step |
| P10 | damaged_packaging | Home & Kitchen, West | Nov 2024-Jan 2025 | Festive overload, fragile items |

Each issue interpolates the theme's incident probability from `base_rate` (severity 0) to `max_rate`
(severity 1) inside its scope. Measured recovery of these signals is in [data_profile.md](data_profile.md).

## Outputs
`python -m voicesageai.generator --out data --seed 42 --scale default --dirty-rate 0.02`

| Path | Content | Visible to the product? |
|---|---|---|
| `data/raw/*.csv` | 7 source tables exactly as a source system would export them, with realistic defects | **Yes** (this is the input feed) |
| `data/ground_truth/planted_issues.csv` | the answer key above | No |
| `data/ground_truth/feedback_labels.csv` | true sentiment, primary/secondary theme, sarcasm, spam, PII flags per feedback id | No (evaluation only) |
| `data/ground_truth/ticket_labels.csv` | true theme and incidents per ticket | No |
| `data/ground_truth/order_incidents.csv` | what actually went wrong on each order + latent experience score | No |
| `data/ground_truth/customer_truth.csv` | true archetype per customer (to score segmentation) | No |
| `data/ground_truth/injected_defects.csv` | every injected defect (table, key, column, type) | No (scores the DQ layer) |
| `data/ground_truth/manifest.json` | seed, scale, row counts, content hashes | - |

Scales: `tiny` 400, `small` 3,000, `default` 20,000, `large` 60,000 customers. Same seed => byte-identical output.

## How ground truth scores each later phase
| Phase | Evaluated against | Metric |
|---|---|---|
| Data quality | `injected_defects.csv` | defect recall / precision per type |
| Sentiment | `feedback_labels.true_sentiment` (spam excluded) | macro-F1 overall, by language, by source |
| Themes / topics | `feedback_labels.true_theme` | theme F1; planted-issue recovery in top-N topics |
| Emerging-issue detection | `planted_issues.csv` | detection lag and false-alarm rate |
| Segmentation | `customer_truth.archetype` | adjusted Rand index, purity |
| Revenue-at-risk | experience -> reorder mechanism | estimate vs simulated retention gap |

## Realism features (so models cannot cheat)
- Compositional text: openers, cores, details, closers, connectors give thousands of surface forms per theme
- Three languages with region/tier-dependent mix; Devanagari Hindi and romanised Hinglish
- Noise: typos, casing, emoji, hashtags, repeated punctuation, truncation
- Hard cases: sarcasm (positive words, negative label), mixed sentiment, secondary themes, mild issues shrugged off
- Rating/sentiment mismatch (3% random flips), unlinked social posts, brand-level posts with no order
- Raw-feed defects: duplicates, near-duplicates, orphan keys, bad dates, mojibake, HTML entities, spam, PII

## Known limitations (documented on purpose)
- Text comes from phrase banks, so sentiment/theme scores will be **optimistic** relative to real reviews. The
  plan is to also benchmark sentiment on a real public review dataset and report both numbers.
- Customer behaviour is a simplified stochastic model; associations are real inside the simulation but are not
  evidence about any real retailer.
- Revenue-at-risk is an association-based estimate by design (see KPI dictionary).
