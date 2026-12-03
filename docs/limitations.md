# Final limitations

Read this before relying on any number. All results are on a **synthetic** world (InsightRetail India, seed 42); the answer key makes them checkable but also makes them friendlier than real data.

## Data and evaluation
* Text is generated from templates, so held-out NLP scores (sentiment macro-F1 0.996) overstate real accuracy. The independent 60-item challenge set (accuracy 0.85 sentiment, 0.77 theme) is the honest estimate, and it is small.
* Annotation is simulated (4% label noise). Real use needs real annotators and an agreement check.
* **Unmet exit criterion:** a benchmark on a real public review dataset. No external data was reachable during the build.
* Thresholds (alert z-scores, surge rules, monitoring limits) were tuned on seed 42. Other data needs its own calibration.
* At smaller generator scales (the demo) the metrics are not meaningful: for example the held-out split can be empty and topic recovery drops.

## Methods
* The retention gap is an association adjusted for region, channel and loyalty tier, not a causal effect. It covers only customers who write feedback, so it is a lower bound on churn exposure (Spearman with true penalties 0.62).
* Revenue at risk is a run-rate estimate, not a forecast.
* Sarcasm is not solved (F1 0.33). Topic discovery needs about 100 topics to recover 10/10 planted themes; it suggests, the classifier decides.
* Surge detection alerts late on rare issues (72 days for damaged packaging in West Home & Kitchen) and raises small-count false alarms (16 of 93 alerts matched no planted issue). The chronic issue (size charts) is ranked by priority, not alerted.
* The KPI scan alone finds 4 of 9 planted issues; text-based alerts find 9 of 9.

## Operations
* Monitoring "data age" is informational because the data is historic; enable `check_wall_clock` for live feeds.
* PSI drift uses a 90-day window and needs 300 rows; low-volume slices are not covered.
* Single machine, single warehouse file; no high availability, no concurrent writers.
* Access control is user name + password with roles (plus API keys for scripts). No TLS, single sign-on, multi-factor, password expiry or reset by e-mail, and sessions live in memory (an API restart signs everyone out).
* The Docker image and compose file are written but were **not built or run** (no Docker in the build environment).
* The dashboard has no automated browser tests (checked by hand in a browser at two widths) and ships a ~550 KB script bundle.
* Review text is synthetic and masked; a real deployment must re-verify PII masking before enabling the `text` scope.

## Departments, ranges and issues (enhancement round)
* Departments are assigned per complaint theme in `contracts/actions.yaml`; a theme belongs to exactly one department, and customer-level data is not split by department.
* Issue status lives in `data/issues.db`, separate from the warehouse, so it survives pipeline runs; a theme that disappears from a later run keeps its history. Back it up with the rest of `data/`.
* In a date range, themes and KPIs are monthly (any month touching the window counts whole). Revenue at risk uses the window's volume with the all-history retention gap, so very short windows are noisier; the window length has a floor of a quarter month.
* Presets count back from the newest data in the warehouse, not from today.
* Admins can see who resolved an issue but cannot change status; only a department head of the owning department can.
* Department roles cannot use API keys (keys have no department). Role changes and disabling apply on the user's next request.
* Dashboard checked by hand at 1920x1080 and phone width in light and dark; no automated browser tests.

## Languages and the live feed (multilingual round)
* The ten new languages are written by the project (native-script phrase packs with three phrasings per theme), not collected from real customers. A native speaker should review every pack before the wording is quoted anywhere; scripts and grammar were checked by tests, not by a reader of each language.
* Real social text is also romanised (Tamil, Bengali and others typed in Latin letters) and heavily code-mixed. Only Hindi has a romanised form (Hinglish) here; the others appear in their own script plus English brand names.
* Language detection is script-based. Hindi vs Marathi (both Devanagari) is decided by function words and endings and is wrong on short texts (about 3 of 130 phrasings in a check). Assamese, Maithili, Konkani and other languages are not covered.
* The 60 new hand-written challenge reviews have 6 per language, so per-language accuracy there has wide error bars. Odia and Punjabi have few reviews overall, and Odia has almost no held-out rows.
* "Up to now" is simulated: the feed is regenerated through the current minute with the same seed. History is rebuilt on each refresh (not appended), so figures for past months can change slightly between refreshes. A real deployment replaces the simulator with an export from the source systems; the pipeline after it is unchanged.
* The cut-off for future dates is the run date, so a PC with a wrong clock or time zone quarantines or accepts the wrong rows.
* The KPI scan alone now finds 2 to 3 of the 9 testable issues on the default feed (it found 4 before the language change reshuffled the random draw); the text-based alerts find 13 of 14. Treat the KPI-only count as noisy.

## Refresh button and speed (latest round)
* The refresh regenerates the simulated feed through now; with a real source the first step would load new rows instead. History is rebuilt, not appended.
* The scheduled task runs only while the user is signed in to Windows.
* Speed figures (4.7 to 57 frames per second idle, 0.80 to 0.45 s per page) were measured in headless Chromium with the CPU slowed four times, not on the user's PC.
* The browser caches API answers for two minutes; another person's change can take up to that long to appear.
* Two bugs that depended on the run date (missing values treated as text in the defect injector and spam check) were found by running the real refresh and are fixed and tested; other date-dependent behaviour was checked only by a 20-date sweep at small scale.

## Real data (Olist round)
* Olist is **Brazilian, Portuguese and from 2016 to 2018**. It is real, but it is not Indian retail, it is not current, and it has no "up to now"; the Refresh data button and the daily schedule apply to the simulated data only.
* Olist has no support tickets, returns, NPS or product cost. Those parts are empty (and the KPIs hidden) for it; nothing is invented.
* Sentiment labels are the customers' own star ratings (real); **theme labels are keyword rules** (weak). Theme accuracy for Olist measures agreement with the rules, not with people. Themes with fewer than 30 rule matches are folded into the general theme.
* Only about 42% of Olist reviews contain text; only those are used.
* About 2 to 3% of Olist customers buy twice, so the retention gap cannot be measured. The platform reports **revenue exposed** for it, a size-of-problem figure, not a prediction of loss.
* Held-out sentiment for the real reviews is accuracy 0.80, macro-F1 0.65 (three classes; neutral 3-star reviews are the hardest). Confidence below 0.7 is weak (accuracy 0.42 to 0.59).
* Portuguese language detection is rule-based (87% of Olist reviews recognised; short reviews such as "Recomendo" may be read as English). The stored language label is what the filters use.
* Licence: Olist is CC BY-NC-SA 4.0, **non-commercial**. Credit Olist; share derivatives under the same licence.

## Language understanding additions (step 2)

* The language-ID model is trained on translated product reviews (IndicSentiment); its 99.97% is on the same kind of text. Informal, code-mixed or very noisy text will score lower. Latin-script text still uses the marker-word rules.
* The multilingual transformer has not been benchmarked on this project's data until you run `--transformer`; the code path is tested with a stand-in encoder only.
* The romanised-text test uses rule-based romanisation, which is cleaner than real typing. Treat its scores as an upper bound.
* Aspect-level sentiment is judged on only 20 hand-written reviews, and its confidence threshold was set on the same set. Its errors are mostly the underlying sentiment and theme models misreading a short clause.
* Clauses are the unit: two aspects joined with no marker stay together.

* The transformer default is tested with a stand-in encoder and for the automatic fallback; it has not been run on the real model inside the full pipeline until you run it. The first run is slow (model download and embedding). Its per-language routing is decided on a 20% hold-out of the annotation file, so languages with few annotated rows (under 30) stay on the transformer by default. The model is retrained from scratch every run (the encoder cannot be saved with the TF-IDF files).

## Decision logic additions (step 3)

* Causal effects are observational. Only customers who ordered are compared, and hidden factors (for example a customer's mood) can still bias them; the robustness (E-value) column shows how fragile each result is. Rare themes get "too few orders". Datasets with almost no repeat buyers (Olist) report no causal effect.
* The what-if simulator inherits those uncertainties; it assumes a fix removes the problem for the chosen share of orders and that the measured loss then disappears.
* Forecasts cannot predict a sudden, brand-new problem; for noisy themes they are no better than a naive guess (the page shows the backtest skill).
* Root causes show concentration, which is where to look first, not proof of cause. On the simulated data about two thirds of the planted causes were found.
* Quote search matches words (TF-IDF) unless the transformer engine stored embeddings, in which case it matches meaning.

## Ask your data additions (step 4)

* It understands the question types listed in README 4n, in English. It matches patterns and words, so unusual phrasing, spelling mistakes in problem names, or several questions in one sentence can be misread. The line "Understood as" shows the reading; rephrase if it is wrong. It does not use a language model, so it will not follow up on earlier answers.
* It can only answer from what the pipeline has already computed (priorities, forecasts, root causes and so on). A question that needs a new calculation gets the nearest available answer or "not understood".
* The newest month is left out when it is still in progress; compare dates in the answer text with your own data cut-off.
* Quote answers inherit the review-text limits: matching by words unless the transformer engine stored embeddings.

## Production quality additions (step 5)

* Single sign-on is tested against a stand-in identity provider and in a browser, **not** against a real Entra, Google or Okta tenant. Provider differences (claim names, issuer format) may need a change in `sso.json`.
* The Docker image, the Caddy proxy and the CI Docker job have **not been run**; Docker was not available where this was built. The first build may need small fixes.
* Browser tests use Chromium only, on the simulated data; they check that pages open and key flows work, not pixel appearance.
* The warehouse is still rebuilt in full whenever the data changes. Skipping unchanged runs and remembering embeddings save time, but there is no row-by-row incremental load and no PostgreSQL support.
* Sessions are persistent; the pending single sign-on handshake and the login lockout counters are kept in memory, so a restart during sign-in just asks the person to try again. One API process is assumed.
* Alerts go through Slack incoming webhooks and plain SMTP with an optional password; other chat tools and OAuth mail are not supported. The send list is kept in `data/notified.json`; deleting it re-sends current alerts.

## Did the fix work? (closing the loop)

* A before-and-after comparison, not an experiment: other changes at the same time (a campaign, season, another fix) cannot be separated. The control check only catches shifts that affect many problems at once.
* It needs at least 3 complete weeks after the fix and 10 mentions before; small or narrow problems often give "too few" or "no clear change". On the simulated data 9 of 13 planted fixes were detected.
* The result depends on the dates people record. The status buttons take an optional "Fix took effect on" date; without it the day of the click is used.
* It measures how often customers mention the problem, not the business outcome. It does not measure the related KPI (for example on-time delivery) before and after.
