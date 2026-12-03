# Findings: result vs target, by phase (synthetic data, seed 42)

| Phase | Measure | Result | Target / reference | Met |
|---|---|---|---|---|
| 1a | Planted issues recoverable from the data | 9 non-chronic + 1 chronic | all ten present | yes |
| 1b | Injected defects detected | recall 100%, 0 false-positive rows, 0 PII leaks | recall >= 95%, no leaks | yes |
| 1b | Warehouse data tests | 87/87 | all | yes |
| 2 | KPI scan: planted issues found | 4 of 9 | baseline for NLP | yes |
| 2 | Segmentation vs hidden archetypes (ARI) | 0.166 | reported, no target | n/a |
| 3 | Sentiment macro-F1 (held-out) | 0.996 (lexicon 0.807) | >= 0.80 | yes, optimistic |
| 3 | Challenge-set sentiment / theme accuracy | 0.85 / 0.77 | honest estimate | n/a |
| 3 | Planted themes recovered by topics | 10/10 at 100 topics | >= 85% | yes |
| 3 | Real public benchmark | not run | roadmap criterion | **no** |
| 4 | Planted issues alerted | 9 of 9, median lag 16 days | all, with lag | yes |
| 4 | False alerts | 16 of 93 | reported | n/a |
| 4 | Retention gap vs true penalty (Spearman) | 0.62 | > 0.5 | yes |
| 4 | Revenue at risk | INR 1.34 M/yr | n/a | n/a |
| 5 | Dashboard KPI = semantic-layer value | tested | equal | yes |
| 6 | Pipeline monitoring on the published run | OK, challenge accuracy 0.85 | >= 0.75 | yes |
| 6 | Automated tests | see README 4g | all pass | yes |

The central finding: KPI monitoring alone sees 4 of 9 issues; reading what customers write sees 9 of 9, about two weeks after onset, and attaches a money figure and an owner. Caveats: `docs/limitations.md`.

## Update: multilingual feed through 29 Oct 2026 (seed 42, default scale)
These figures come from the run described in README 4i and replace the earlier ones where they overlap.
* 13 languages, 20,049 feedback rows, 89,910 orders. Quarantine: 0.6 percent of customers, 1.4 percent of orders, 3.9 percent of feedback.
* Sentiment macro-F1 0.988 (lexicon baseline 0.818), theme accuracy 0.946, language detection 0.986 on 19,260 rows.
* Hand-written challenge set (120 reviews, 13 languages): sentiment 0.883, theme 0.70.
* Surge alerts: 13 of 14 non-chronic planted issues, median lag 16 days. The two issues still active on the last day (damaged Electronics packaging in the West, spoiled Grocery in the North) were alerted on 11 October.
* Measurement caveat: the held-out numbers come from the same generator as training. Only the challenge set is independent.
