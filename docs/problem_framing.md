# Activity 1: Problem Framing & Success Metrics

## Problem statement
InsightRetail India receives feedback through surveys, reviews, support interactions and social channels,
but the information is fragmented. Management cannot consistently detect emerging issues, link sentiment to
commercial behaviour, or prioritise interventions on one evidence base.

## Analytical questions
1. What are customers complaining about, and how is that changing over time?
2. Which categories, regions, channels and customer segments are most affected?
3. How do negative experiences relate to repeat purchase, revenue and resolution outcomes?
4. Which issues should be fixed first, given prevalence, revenue exposure and fixability?
5. Are interventions improving the KPIs after they are made?

## Stakeholders
| Stakeholder | Need |
|---|---|
| Head of CX | Executive view of experience health and top risks |
| Category / product managers | Theme and quality issues for their category |
| Logistics and operations | Delivery and fulfilment drivers by region and courier |
| Support leadership | Resolution performance, reopen drivers |
| Analysts | Explorable, trustworthy, exportable data |

## Success metrics (targets are initial hypotheses to validate on the data)
| Metric | Target |
|---|---|
| Sentiment model macro-F1 on labelled sample | >= 0.80 |
| Planted-theme recovery (synthetic ground truth) | >= 85% of planted themes surfaced in top-N topics |
| Data-quality pass rate after cleaning | >= 98% of rows pass contract checks; rejects quarantined, not dropped |
| Pipeline reproducibility | Full run from raw to marts with one command, identical outputs under fixed seed |
| Decision utility | >= 5 evidence-backed, ranked recommendations with estimated KPI impact |
| Time to insight | New week of data to refreshed dashboard in under 10 minutes locally |

## Evidence of completion
Signed-off KPI dictionary, source contracts, architecture diagram, and this document committed in the repo.

## Assumptions, risks, limitations
- Data is synthetic plus public reviews; findings validate the method, not InsightRetail's real performance.
- Sentiment-to-revenue links are associations; causal claims need experiments.
- Hinglish and code-mixed text lowers model accuracy; evaluate by language.
- Synthetic ground truth risks being easier than real data; calibrate difficulty with noise and ambiguous cases.
