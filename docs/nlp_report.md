# Phase 3: NLP Engine Report

Model version 1, trained on 3,963 annotated rows (fingerprint `f2318e28a9`). Training used the annotation file only; the answer key was read afterwards for this report.

## 1. Predictions

Scored 17,884 feedback rows.

Predicted sentiment mix:

| sentiment | rows |
|---|---|
| positive | 9853 |
| neutral | 4141 |
| negative | 3890 |


Top predicted themes:

| theme | rows |
|---|---|
| great_quality | 4598 |
| general_neutral | 3535 |
| fast_delivery | 2175 |
| other_positive | 1969 |
| good_value | 981 |
| delivery_delay | 807 |
| refund_delay | 638 |
| size_fit | 480 |
| poor_quality | 416 |
| other_negative | 323 |


## 2. Held-out evaluation (rows the model never trained on)

- Sentiment macro-F1 **0.9963** (accuracy 0.9971, n=13,921); lexicon baseline 0.8066.
- Theme accuracy **0.967**, macro-F1 0.8309, top-2 coverage 0.9981.
- Caveat: held-out rows come from the same generator as the training rows, so this number is optimistic. The independent challenge set below is the honest generalisation estimate.

| slice | n | macro_f1 |
|---|---|---|
| language=en | 8168 | 1 |
| language=hi | 1851 | 0.99 |
| language=hinglish | 3902 | 0.99 |
| sarcastic | 61 | 0.33 |
| unseen wording | 7726 | 0.99 |


Confidence calibration (accuracy rises with the model's own confidence):

| confidence | n | accuracy |
|---|---|---|
| (-0.001, 0.5] | 44 | 0.82 |
| (0.5, 0.7] | 274 | 0.89 |
| (0.7, 0.9] | 4,066 | 1 |
| (0.9, 1.0] | 9,537 | 1 |


Language detection accuracy: **0.983** on 17,884 rows.

## 3. Independent challenge set

60 hand-written reviews in English, Hinglish and Hindi, wording the generator never produced. Sentiment accuracy **0.85** (lexicon baseline 0.4); theme accuracy **0.7719** on 57 unambiguous items. By language: {'en': 0.75, 'hi': 0.85, 'hinglish': 0.95}.

## 4. Are the planted issues visible in the predicted themes?

Predicted theme share inside each planted issue's slice and window versus the same slice outside it (percent).

| issue | theme | n_inside | share_inside | share_outside | lift |
|---|---|---|---|---|---|
| P01 | delivery_delay | 60 | 26.67 | 4 | 6.67 |
| P02 | refund_delay | 7979 | 6.98 | 0.82 | 8.54 |
| P03 | poor_quality | 95 | 23.16 | 1.56 | 14.82 |
| P04 | app_crash | 737 | 6.92 | 0.46 | 15.17 |
| P05 | size_fit | 813 | 16.73 |  |  |
| P06 | payment_failure | 203 | 8.87 | 0.9 | 9.84 |
| P07 | stale_expired | 46 | 26.09 | 1.69 | 15.45 |
| P08 | unresponsive_support | 483 | 5.38 | 0.49 | 10.9 |
| P09 | hidden_charges | 287 | 6.97 | 0.24 | 29.64 |
| P10 | damaged_packaging | 62 | 6.45 | 0.47 | 13.65 |


## 5. Unsupervised topic discovery

NMF over 3,902 negative reviews, no labels. Planted themes recovered (a topic that is at least half that theme): **10/10** at 100 topics.

| theme | topic | purity | recall | recovered |
|---|---|---|---|---|
| delivery_delay | 42 | 1 | 0.0530 | True |
| refund_delay | 41 | 1 | 0.0250 | True |
| poor_quality | 15 | 1 | 0.1080 | True |
| app_crash | 36 | 0.95 | 0.2680 | True |
| size_fit | 52 | 1 | 0.0660 | True |
| payment_failure | 91 | 0.53 | 0.4880 | True |
| stale_expired | 51 | 1 | 0.1680 | True |
| unresponsive_support | 77 | 0.72 | 0.2200 | True |
| hidden_charges | 74 | 0.83 | 0.2290 | True |
| damaged_packaging | 48 | 1 | 0.0870 | True |


Recovery by number of topics:

| topics | recovered | of | rate |
|---|---|---|---|
| 20 | 4 | 10 | 0.4 |
| 40 | 5 | 10 | 0.5 |
| 60 | 6 | 10 | 0.6 |
| 100 | 10 | 10 | 1 |


Largest topics:

| topic | top_terms | docs |
|---|---|---|
| 98 | बहुत, करूँगा।, दोबारा, ऑर्डर करूँगा।, दोबारा ऑर्डर, ऑर्डर, खराब, बहुत खराब | 141 |
| 1 | will money, when will, tell when, tell, can, can tell, nobody can, stuck nobody | 96 |
| 2 | way past, past, joke, promised, promised date, past promised, date delivery, delivery joke | 81 |
| 91 | payment, out, gateway, complete, gateway kept, could, payment gateway, timing | 76 |
| 8 | has come, ago, days ago, come, ago refund, returned, returned item, still has | 75 |
| 6 | again, rescheduling, kept rescheduling, rescheduling delivery, courier kept, delayed, delivery delayed, delayed again | 68 |
| 13 | tracking has, updated, has updated, stuck tracking, tracking, stuck, has, days | 67 |
| 97 | again, will again, will, never again, never, disappointed, again onlineshopping, week never | 66 |
| 4 | has been, back even, credited back, credited, been credited, even, money has, after return | 64 |
| 0 | took, take 3, took over, over, over week, days took, 3 days, take | 63 |
| 62 | ठीक, इसे, कृपया, इसे ठीक, कृपया इसे, ठीक करें।, करें।, खराब | 62 |
| 7 | lag, lag raha, time lag, 10 din, bolte, bolte 7, raha bolte, refund time | 60 |

