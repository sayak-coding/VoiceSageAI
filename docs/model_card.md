# Model card: VoiceSageAI NLP engine (v1)

## Intended use
Assign each piece of customer feedback (a) a sentiment (negative, neutral, positive) and (b) one of 24 themes from
`contracts/theme_taxonomy.yaml` (plus an optional second theme), in English, Hinglish (romanised Hindi mixed with
English) and Hindi (Devanagari). The output feeds `fact_feedback_nlp`, `theme_monthly` and KPI 4 (negative sentiment
rate). It supports analysis of *groups* of feedback (themes by month, region, channel); it is not designed to
judge an individual customer.

## Models
| Component | Method |
|---|---|
| Preprocessing | NFKC, URL/handle/placeholder removal, lower-casing, repeated-character collapse, emoji to polarity tokens, an emphasis token for `!!`, Hinglish spelling variants mapped (`nhi`, `nahin` to `nahi`). Negations and intensifiers are **kept** (no stop-word removal). |
| Language detection | Rules: Devanagari share at least 0.3 gives `hi`; Hinglish marker words give `hinglish`; otherwise `en`. |
| Sentiment | TF-IDF (word 1-2 grams + character 2-5 grams) plus three lexicon features, logistic regression (C=1, balanced classes). |
| Theme | Same features without the lexicon features, logistic regression (C=1). A second theme is returned when its probability is at least 0.25. |
| Baseline | Hand-built lexicon with a negation window (`nlp/lexicon_sentiment.py`). |
| Topic discovery | NMF on TF-IDF of negative text, no labels; used to *find* themes, not to assign them. |

## Training data
About 4,000 rows (3,963 in the default run) of **simulated human annotation**: a stratified sample of the answer key
with 4% of sentiment and theme labels flipped at random, excluding injected spam and duplicate rows. The model never
sees the rest of the answer key. With real data this file would be a labelled sample from your own annotators.

## Measured performance (default run, seed 42)
| Test | Result |
|---|---|
| Held-out sentiment macro-F1 (13,921 rows) | 0.996 (lexicon baseline 0.807) |
| Held-out theme accuracy / top-2 coverage | 0.967 / 0.998 |
| Language detection accuracy | 0.983 |
| **Independent challenge set** (60 hand-written reviews) sentiment accuracy | **0.85** (lexicon 0.40); en 0.75, hi 0.85, hinglish 0.95 |
| Challenge set theme accuracy (57 unambiguous items) | 0.77 |
| Sarcastic reviews, sentiment macro-F1 (n=61) | 0.33 |
| Planted themes recovered by unsupervised topics | 10/10 at 100 topics (4/10 at 20) |

## Read these numbers carefully
* The held-out numbers come from the same text generator as the training rows (templated phrasing), so they are
  **optimistic**. The challenge set is the honest estimate of how the model behaves on new wording: expect about
  0.85 accuracy for sentiment and about 0.77 for themes, not 0.99.
* The challenge set is small (60 items). Differences of a few points between languages are not statistically firm.
* Sarcasm is essentially not handled. Sarcastic positives-in-words are usually read as positive.
* Confidence is informative: accuracy rises with `sentiment_conf` (0.82 below 0.5, about 1.0 above 0.7 on held-out
  rows), so downstream views can drop low-confidence rows.

## Known limitations and failure modes
* Short, generic praise in unfamiliar wording ("Quality kaafi solid hai") and constructions such as "Not impressed"
  after neutral facts are the typical sentiment errors.
* Rare themes (app crash, checkout bug, rude support) have few training examples; the model falls back to the
  nearest common theme more often.
* Topic discovery on short, templated, three-language text fragments one theme across many topics; it needs about
  100 topics for full recovery. Treat it as a candidate-finder for a human, not a classifier.
* Code-mixed spellings the lexicon has not seen are only caught through character n-grams.
* Trained on synthetic text. Before using real data, label a real sample, re-run the evaluation, and retrain.

## Reproducibility
Seeded (42). `nlp_model_meta.json` stores the training-set fingerprint and class lists next to the saved model
(`models/nlp_models.joblib`) in each run folder. A test (`test_training_is_deterministic`) checks that two trainings
give identical predictions.

## Monitoring in production (Phase 6)
Every pipeline run scores the model against the independent challenge set (floor 0.75 sentiment accuracy) and tracks input and behaviour drift: PSI of language and sentiment mix (WARN 0.10, ALERT 0.25), low-confidence share, unseen-word share and text length. An ALERT holds the run back from publication. Thresholds: `contracts/monitoring.yaml`; example output: `docs/monitoring_report.md`; final caveats: `docs/limitations.md`.
