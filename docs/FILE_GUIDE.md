# VoiceSageAI: file-by-file guide, end to end, in simple language

This guide explains **every file in the project**: what it is for, and what it does step by step. It is written for someone who knows what the project is for but does not want to read the code. The detailed phase reports are in `README.md`; this file is the map.

**How to read it.** Part 1 tells the whole story in ten steps. Part 2 walks through the folders in the same order as the story. Part 3 follows a single customer review from birth to dashboard. Part 4 is a short glossary.

---

## Part 1. The whole project in one page

**The problem.** A retailer (the client is called InsightRetail India) gets thousands of customer reviews, support tickets and social posts in many languages. Nobody can read them all. VoiceSageAI reads them for the company, works out *what customers are unhappy about*, *what it costs*, and *what to fix first*, and shows it on a dashboard where each department can track its own fixes.

**No real data was available, so the project builds its own world.** A simulator creates 20,000 customers, about 90,000 orders and 20,000 reviews, in 13 languages, with some problems deliberately planted (for example "late deliveries in the South in August"). Then the rest of the system is tested on whether it *finds* those planted problems. That is how we know it works.

**The ten steps from nothing to dashboard**

| # | Step | In plain words | Main files |
|---|---|---|---|
| 1 | Define | Decide the questions, the metrics and the exact shape of every table before writing code. | `contracts/*`, `docs/problem_framing.md` |
| 2 | Simulate | Create a believable company: customers, orders, deliveries, returns, tickets, reviews. | `generator/*` |
| 3 | Make it messy | Damage about 2% of the data on purpose (wrong dates, junk text, duplicates, private numbers) and keep a secret answer key. | `generator/dirty.py` |
| 4 | Land | Copy the incoming files into a locked, checksummed folder so nothing can be changed afterwards. | `ingestion/*` |
| 5 | Clean | Repair what can be repaired, set aside what cannot, hide private data, and record every change. | `quality/*` |
| 6 | Store | Build a tidy database (a "star schema") with SQL and test it. | `warehouse/*`, `warehouse/*.sql` |
| 7 | Understand | Teach a text model to read each review: how does the customer feel, and what is it about? | `nlp/*` |
| 8 | Measure | Turn the data into KPIs, customer groups and an early scan for trouble. | `warehouse/kpi.py`, `mining/*` |
| 9 | Decide | Work out revenue at risk, rank problems, raise alarms when a problem is growing, write recommendations. | `intelligence/*` |
| 10 | Serve and run | Publish safely, watch for problems, show it on a dashboard with sign-in, roles, an issue tracker and a Refresh button. | `ops/*`, `api/*`, `dashboard/*` |

**Two ideas that explain most design choices**

1. *Nothing is lost silently.* Every row that goes in either comes out clean or sits in quarantine with a reason. Every repair is logged.
2. *Define once, use everywhere.* Table shapes, KPI formulas, themes, roles and thresholds live in `contracts/` as plain files. Code reads them; it does not re-invent them.

**A second, real dataset (added last).** Because no real company data was available, the project also supports a real public dataset, **Olist** (a Brazilian marketplace: about 100,000 real orders and 43,000 written reviews, 2016 to 2018). A small converter (`realdata/olist.py`) turns it into the same seven tables, and it then goes through exactly the same ten steps. It lives in its own folder (`data_real/`), has its own database, and is shown next to the simulated data through a **Dataset** box in the dashboard. The two are never mixed. Details: README section 4k.

**The data folder** (`data/`, created by the system, not by hand)

| Path | What is in it |
|---|---|
| `data/raw/` | The 7 incoming CSV files (customers, products, orders, order_items, deliveries, support_tickets, feedback). |
| `data/ground_truth/` | The secret answer key: the true label of every review and the list of damage that was injected. Only the tests and scoring code read it. |
| `data/annotations/` | The labelled sample that stands in for human annotators; the only thing the text model trains on. |
| `data/landing/` | Locked copies of every ingested feed, with checksums. |
| `data/processed/run_<id>/` | One folder per run: clean tables, audit trail, reports, KPI files, model files. |
| `data/quarantine/run_<id>/` | Rows that were set aside, with the reason. |
| `data/runs/<id>/` | One finished run: its database (`warehouse.sqlite` or `.duckdb`) and its processed files. |
| `data/current.json` | A small pointer saying "serve this run". Changing it is how new data goes live without restarting the dashboard. |
| `data/monitoring/history.jsonl` | Numbers from earlier runs, so the next run can spot sudden changes. |
| `data/ops.log` | A diary of every scheduled run (started, failed, published). |
| `data/users.json`, `data/api_keys.json` | Who may sign in (passwords stored only as hashes) and API keys (stored only as hashes). |
| `data/issues.db` | The issue tracker: status of each problem and who changed it. Kept separate so a new run never erases it. |
| `data/audit.log` | A record of sensitive actions (sign-ins, exports, admin actions, refreshes, refused requests). |
| `data/refresh_task.log` | Output of the daily scheduled refresh. |
| `data_real/` | The same layout as `data/`, but for the real Olist dataset: `olist_source/` (the eight downloaded files), `raw/` (the seven converted tables), `ground_truth/feedback_labels.csv` (star-rating sentiment and keyword themes), `annotations/`, `runs/`, `current.json`, `issues.db`, and `dataset.json` (the dataset's name, currency, language, licence credit, whether it can be refreshed). The dashboard finds it by itself. |

---

## Part 2. Every file, folder by folder

Each entry says **what it is**, then **how it works** as numbered steps where that helps.

### 2.1 Top level of the project

| File | What it is and what it does |
|---|---|
| `README.md` | The main manual. Every phase described in detail, every file documented, and the exact Windows PowerShell commands to run each phase. |
| `pyproject.toml` | The project's "ID card" for Python: name, version, minimum Python (3.10), the libraries it needs and which are optional (DuckDB, scikit-learn, FastAPI, the heavy deep-learning extras). `pip install -e .` reads it so `python -m voicesageai...` works from anywhere. |
| `requirements.txt` | The libraries needed to *run* the project: pandas, numpy, scikit-learn, scipy, pyyaml, duckdb, fastapi, uvicorn. DuckDB is optional at run time because the system falls back to SQLite if it cannot load. |
| `requirements-dev.txt` | Adds the tools for *developing*: pytest (tests), httpx (lets tests call the API), ruff (style checker). |
| `Makefile` | Short names for common commands (`make generate`, `make pipeline`, `make test`, `make serve`, `make dashboard`, `make schedule`, `make demo`, `make users`). Handy on Linux/macOS; on Windows the README gives the full commands instead. |
| `Dockerfile` | A recipe to pack the API, dashboard and scheduler into one container image. Runs as a non-root user and has a health check. **Not tested** in the authoring environment (no Docker there). |
| `docker-compose.yml` | Starts that image as `api` (the dashboard) and, on request, `scheduler` (one pipeline run). Everything that changes lives in the mounted `./data` folder. |
| `.dockerignore` | Tells Docker which files to leave out of the image (the `data` folder, tests, docs, caches, the virtual environment, `_phase0.zip`). |
| `.gitignore` | Tells Git which files never to save: caches, the virtual environment, raw data, secrets such as `.env`. |
| `.github/workflows/ci.yml` | The automatic check on GitHub: on every push it installs the project, runs ruff and runs all tests. |
| `_phase0.zip` | The very first project skeleton (empty folders and starter files) from Phase 0, kept for history. Not used by the code. |
| `demo_data/` | What `python -m voicesageai.ops.demo --data demo_data` produced: a small ready-to-serve data folder (raw files, a published run, the pointer, logs). Safe to delete; the demo recreates it. Not used by the tests. |
| `src/voicesageai.egg-info/` | Files Python writes when you run `pip install -e .`. Generated; never edit. |

### 2.2 `contracts/`: decisions written down as data

These files are the project's rulebook. Changing behaviour usually means editing one of these, not the code.

| File | What it holds |
|---|---|
| `source_contracts.yaml` | The exact shape of the 7 incoming tables: every column, its type, whether it may be empty, allowed values, and how tables link (foreign keys). Includes the 13 language codes and the spellings that map to them (for example "Bengali" to `bn`). The generator, the cleaner and the docs all read this. |
| `dq_policy.yaml` | The data-quality rules: the "today" cut-off for future dates (`as_of: today`), how many days of slack, which missing values become `Unknown`, language name aliases, privacy masking switches, and the spam-detection thresholds. |
| `theme_taxonomy.yaml` | The list of 24 themes customers talk about (17 complaints such as late delivery, damaged packaging, payment failure, app crash, hidden charges; plus praise and neutral themes). For each: its type, the stage of the customer journey, a label, and a "fixability" score used when ranking problems. One list shared by the generator, the text model and the priority score. |
| `planted_issues.yaml` | The deliberately planted problems (P01 to P15): which theme, where (region, channel, category), when, and how strong. Fifteen issues from 2024 to 2026. The system is graded on finding these. |
| `kpi_definitions.yaml` | The 10 business KPIs (average rating, CSAT, NPS proxy, negative sentiment rate, repeat purchase within 90 days, resolution time, reopen rate, on-time delivery, return rate, net revenue), each defined once as a formula. Small groups (under 30 rows) are hidden. |
| `monitoring.yaml` | Thresholds for the health checks: how far apart the feeds may be, how big a drop in rows is suspicious, how much the language mix may shift. Ladder: OK, INFO, WARN, ALERT. |
| `access.yaml` | Roles and what each may do. Roles: viewer, analyst, admin, department user, department head. Permissions ("scopes"): company, metrics, text, export, resolve, users, admin. |
| `actions.yaml` | The playbook: for each complaint theme, which department owns it, who is accountable, what to do, and how to know it worked. Also how issues are assigned to departments. |
| `nlp_challenge_set.csv` | 120 hand-written reviews (English, Hinglish, Hindi and the ten other languages) that the generator never produced. A fairer exam for the text model than its own kind of data. |
| `datasets/olist/` (3 files) | The **overrides** for the real Olist dataset. `source_contracts.yaml`: same seven tables, but Brazilian regions, 12 product groups, one channel, Brazilian payment methods, language `pt`, no product cost, currency BRL, and "price problems as revenue exposed" instead of "revenue at risk". `monitoring.yaml`: the weekly-volume check is off because the last weeks of the Olist extract are sparse. `nlp_challenge_set.csv`: 33 hand-written Portuguese reviews. Any contract file not in this folder falls back to the normal one. |

### 2.3 `docs/`: written reports

Most of these are **generated from real runs**, so they cannot drift from the code.

| File | What it is |
|---|---|
| `problem_framing.md` | The business problem, success targets (for example sentiment accuracy) and scope. |
| `source_schema.md` | Human-readable version of `source_contracts.yaml` (made by `scripts/render_schema_docs.py`). |
| `warehouse_schema.md` | Every warehouse table and column, produced from a real build (`scripts/render_warehouse_docs.py`). |
| `kpi_dictionary.md` | Plain definitions of each KPI. |
| `data_generation.md` | How the simulator works and why. |
| `data_profile.md` | Measured proof that the simulated data behaves as designed (made by `scripts/profile_synthetic_data.py`). |
| `data_quality_report.md` | The last cleaning run: rows in, clean, quarantined, repairs, privacy, and recall against the answer key. |
| `eda_report.md` | Exploratory analysis: what drives KPIs, customer groups, and the scan for trouble. |
| `nlp_report.md` | The text model's accuracy, per language, on held-out data and on the hand-written challenge set. |
| `model_card.md` | A one-page "label on the box" for the text model: what it does, data, limits. |
| `intelligence_report.md` | Revenue at risk, priorities, alerts and recommendations for the last run. |
| `method_card_intelligence.md` | How the revenue-at-risk and priority formulas work and their limits. |
| `monitoring_report.md` | The last run's health checks. |
| `findings.md` | The main results and honest caveats in one place. |
| `limitations.md` | Everything the system does *not* do or cannot prove, round by round. |
| `runbook.md` | How to operate it: start, stop, schedule, refresh, back up, troubleshoot, Docker notes. |
| `FILE_GUIDE.md` | This file. |

### 2.4 `scripts/`: helper programs and Windows tools

| File | What it does |
|---|---|
| `profile_synthetic_data.py` | Builds a data set and writes `docs/data_profile.md` with measured facts (volumes, language mix, planted-issue effects). |
| `query_warehouse.py` | Runs a few example business questions against a warehouse file and prints the answers. A tour of what the database can answer. |
| `render_schema_docs.py` | Turns `source_contracts.yaml` into `docs/source_schema.md`. |
| `render_warehouse_docs.py` | Builds a small warehouse and writes `docs/warehouse_schema.md` from the real tables. |
| `refresh_data.bat` | Windows batch file: opens the project folder, activates `.venv`, runs the refresh (`--engine sqlite` unless you pass `duckdb`), and logs everything with times to `data\refresh_task.log`. This is what the daily task runs. |
| `schedule_refresh.ps1` | PowerShell helper that creates (or with `-Remove`, deletes) a Windows scheduled task "VoiceSageAI Daily Refresh" that runs `refresh_data.bat` every day at 06:00 or a time you give. |

### 2.5 `src/voicesageai/`: the Python package

The folders below follow the order in which data travels.

#### Shared helpers (top of the package)

| File | What it does |
|---|---|
| `__init__.py` | Marks the folder as a Python package (empty). Every folder below has one for the same reason unless noted. |
| `contracts.py` | One small door to the contract files. `load_contracts()` reads `source_contracts.yaml`; `allowed_values()` lists the legal values of a column; `column_types()` gives the type of each column. Used by the generator, cleaner and checks. |
| `org.py` | The organisation model. Reads `access.yaml` and `actions.yaml` to answer: what scopes does a role have, which department owns a theme, which themes belong to a department, and what role choices an admin can offer when creating a user. Used by sign-in and by every department-limited page. |
| `pipeline.py` | **The conductor.** One function, `run()`, performs the ten pipeline steps in order (see Part 3), and a command-line entry. It also holds the "strict" gate at the end: it stops the run if rows do not add up, contract violations remain, warehouse tests fail, or private data leaked. |

#### `generator/`: building the simulated company (steps 2 and 3)

| File | What it does |
|---|---|
| `cli.py` | The command `python -m voicesageai.generator`. Reads options (seed, size, damage rate, `--end` date), builds the world, runs the simulation, injects damage and writes the CSV files and answer key. `--end today` runs the feed up to this minute. |
| `__main__.py` | One line that lets you type `python -m voicesageai.generator`. |
| `config.py` | The settings object (`GeneratorConfig`: seed, scale from tiny to large, damage rate, end date, "as of" moment) and the "scenario engine" that reads `theme_taxonomy.yaml` and `planted_issues.yaml` and answers: how likely is each problem for this customer, product, region and day? |
| `world.py` | Builds the world: regions and cities, couriers, the product catalogue (about 530 products), and 20,000 customers with a behaviour type, a state, and a **language that follows the state** (Tamil in Tamil Nadu, Bengali in West Bengal, and so on, with English, Hinglish and some Urdu mixed in). |
| `simulate.py` | The heart of the simulator, a cause-and-effect story: customers place orders; deliveries happen; incidents (late, damaged, wrong item, payment failure...) lower each customer's hidden "experience score"; a bad experience produces support tickets, reviews with low sentiment, and a lower chance of ordering again. Planted issues raise incident chances inside their region and dates. Nothing is created after the "as of" moment. |
| `textgen.py` | Writes the review, ticket and spam text: picks a theme and a language, builds a sentence from opener + core + connectors + closer, adds typos, emoji, code-mixing and brand handles, and records the true label for the answer key. |
| `lexicon.py` | The phrase banks for English, Hinglish and Hindi (openers, closers, core complaint sentences for each theme, ticket wording). At the end it merges in the ten language packs below. |
| `packs/__init__.py` | The registry of language packs: maps a code like `ta` to its module and script and loads it (`or` is stored as `or_` because `or` is a Python keyword). |
| `packs/bn.py` `mr.py` `te.py` `ta.py` `gu.py` `ur.py` `kn.py` `or_.py` `ml.py` `pa.py` | One phrase pack per language: Bengali, Marathi, Telugu, Tamil, Gujarati, Urdu, Kannada, Odia, Malayalam, Punjabi, each in its own script. Every pack has the same structure: three phrasings for each of the 24 themes plus openers, closers, connectors and ticket wording. Adding a language means copying one file. |
| `dirty.py` | **Damages the data on purpose and keeps a log.** Value defects (mixed case, wrong date formats, negative amounts, broken text encoding, extra spaces, bad categories), structural defects (missing required values, duplicate rows, rows that point to nothing, swapped ticket times, future dates), spam and near-duplicate reviews, and private data (phone numbers, emails) inside text. Every injected defect is written to the answer key so the cleaner can be scored. |

#### `ingestion/`: the locked front door (step 4)

| File | What it does |
|---|---|
| `__init__.py` | Exposes `land`, `verify`, `load_run`. |
| `landing.py` | `land()`: (1) checks all 7 files exist, (2) copies them unchanged into a new run folder, (3) writes a manifest with each file's checksum and row count, (4) leaves no half-made folder if something is missing. `verify()` recomputes the checksums later and reports tampering. |
| `loader.py` | `load_table()` / `load_run()`: reads each CSV with **every column as text** and empty fields as `None`, so nothing is silently converted. Turning text into numbers and dates is the cleaner's job, and each conversion is logged. |

#### `quality/`: cleaning and the quality gate (step 5)

| File | What it does |
|---|---|
| `policy.py` | Loads `dq_policy.yaml` and derives the "clean contract" (the rules the *cleaned* data must satisfy). |
| `text.py` | Small, pure text helpers with no database: spot and fix garbled characters (mojibake), HTML entities, extra spaces and fancy punctuation; mask phone numbers and emails; compute a spam score from repetition, promo words and missing rating. |
| `contract_check.py` | The inspector. `check_table()` compares a table with its contract and returns one line per broken rule (wrong type, empty required field, bad value, wrong date format, out of range, duplicate key, orphan link). Used on the raw data (to show the mess) and again on the clean data (to prove it is fixed). `pass_rate()` summarises. |
| `cleaner.py` | **The cleaning engine** (the biggest file in this folder). For each table, in a fixed order: (1) remove exact duplicates; (2) strip spaces; (3) normalise ids, categories and language names; (4) parse dates and numbers; (5) repair what can be repaired with certainty (case, spaces, date format, sign, encoding), set unfixable values to empty rather than guessing, and fill required-but-missing categories with `Unknown`; (6) flag rows that cannot be saved (future dates, missing required time, bad links, spam, empty text, near-duplicates); (7) mask private data in text; (8) move flagged rows to quarantine with the first reason. Every change is one line in the audit trail, and input rows always equal clean rows plus quarantined rows. |
| `evaluate.py` | Grades the cleaner against the answer key: of the defects that really changed data, how many did it catch (recall), how many of its actions were right (precision), and did any private data survive. Used only by reports and tests, never by the cleaner. |
| `report.py` | Writes the data-quality report in Markdown for a run. |

#### `warehouse/` (Python part) and `warehouse/*.sql`: the tidy database (step 6)

| File | What it does |
|---|---|
| `warehouse/engine.py` | A small adapter so the same SQL runs on **DuckDB** (fast) or **SQLite** (always available, used when DuckDB is blocked on a PC). Load a table, run SQL files, query. It now stops with a clear error if the SQL folder is missing. |
| `warehouse/build.py` | Builds the database: (1) derive helper columns from the clean tables, (2) load them as `clean_*`, (3) build the date dimension and reference dimensions (channel, region, source, language, theme), (4) run the staging SQL, (5) run the marts SQL. |
| `warehouse/tests.py` | Data tests written as SQL: each is a question that must return 0 (no duplicate order ids, no orphan links, shares add to 100%...). Separate sets exist for the base warehouse, KPI table, NLP tables and intelligence tables. |
| `warehouse/kpi.py` | Reads `kpi_definitions.yaml` and compiles each KPI into SQL that fills the single table `kpi_monthly`. |
| `warehouse/__init__.py` | Exposes the builder, the engine and the test runners. |
| `warehouse/staging/10_stg_orders.sql`, `20_stg_deliveries.sql`, `30_stg_tickets_feedback.sql` | Staging: turn the `clean_*` tables into join-ready `stg_*` tables with consistent keys. |
| `warehouse/marts/10_dim_customer_product.sql` | The customer and product dimensions, with a special member `-1` for "unknown or anonymous" so no fact ever has an empty link. |
| `warehouse/marts/20_fact_orders.sql` | `fact_orders`: one row per order with its delivery details folded in. |
| `warehouse/marts/30_fact_tickets_feedback.sql` | `fact_tickets` and `fact_feedback`: one row per ticket and per review. |
| `warehouse/marts/40_views.sql` | The view `v_feedback_enriched`: a review joined to everything about it (date, region, channel, category, language) so analysts and the dashboard filter without writing joins. |
| `warehouse/nlp_theme_monthly.sql` | Builds `theme_monthly`: the share of each month's reviews on each theme, per slice, hiding slices under 30 reviews. |

#### `nlp/`: teaching the computer to read reviews (step 7)

| File | What it does |
|---|---|
| `preprocess.py` | Cleans text *for the model* without throwing away meaning. Keeps negations ("not good"), emphasis, emoji and the vowel signs of every Indian script; removes web links, handles and masked private data. `detect_language()` decides the language from the Unicode script of the letters (Hindi vs Marathi, both Devanagari, are told apart by common words and endings, which can be wrong on very short text). |
| `lexicon_sentiment.py` | A simple rule-based sentiment scorer from word lists. It is the **baseline**: a learned model is only worth keeping if it beats this. |
| `lexicon_indic.py` | Positive and negative word stems for the ten Indian languages. Matched as word *beginnings*, because these languages attach endings to words. |
| `annotate.py` | Simulates human annotators: draws a balanced sample (with a minimum per language), takes the true labels from the answer key, and flips a few (about 4%) to imitate human mistakes. The model trains **only** on this file. |
| `models.py` | The model itself: TF-IDF features of words and of character groups, fed to logistic regression. Character groups make it robust to spelling variants and to any script, so it needs no per-language code. Trains in seconds on a laptop, no GPU, and can show the words that drive each decision. |
| `topics.py` | Finds themes **without labels** (NMF topic discovery on negative reviews) and later checks how many of the planted themes it rediscovered. |
| `langid.py` + `langid_model.npz` | **Language identification trained on real Indian reviews.** Script rules cannot tell Hindi from Marathi or Bodo (all Devanagari) or Bengali from Assamese. This is a small character n-gram model (weights stored as plain arrays, 0.8 MB, no pickle). Held-out accuracy 99.97% over 13 languages (99.5% on texts of six words or fewer). `detect_language` uses it for Devanagari text; the extra Assamese and Bodo labels are only used by the benchmark because the data contract has neither. Retrain: `python -m voicesageai.nlp.langid train --source data_real/india_source`. |
| `embed.py` | **Multilingual transformer option.** A frozen encoder (default `intfloat/multilingual-e5-small`, 100 languages) plus the same logistic regression, behind the same `fit` / `predict_proba` interface as the TF-IDF model. Needs `pip install sentence-transformers`. Also holds `HybridClassifier`: the pipeline option that uses the transformer where it is better and TF-IDF where it is not (decided per language on held-out annotated rows; Bodo always goes to TF-IDF), and `CachedEncoder` (each distinct text is embedded once). It is the default text model; if the transformer cannot load, `nlp/run.py` falls back to TF-IDF for the whole run and says so in the report. Force TF-IDF only with `--nlp-model tfidf` or `$env:VOICESAGE_NLP_MODEL="tfidf"`. Used by `python -m voicesageai.realdata india --transformer` to compare it with TF-IDF, including a cross-lingual test (train on English only, score Indian languages).  |
| `aspects.py` | **Aspect-level sentiment.** Splits a review at contrast words ("but", "lekin", "लेकिन", "কিন্তু" ...) and sentence marks, scores each clause for theme and sentiment, so "delivery was fast but packaging was bad" gives one positive and one negative. `python -m voicesageai.nlp.aspects "<review>"` or `... evaluate` (20 hand-written mixed reviews in `contracts/aspect_challenge_set.csv`). |
| `evaluate.py` | The honest exam, using the answer key on reviews the model never saw: sentiment and theme accuracy, accuracy by confidence level, by language, on the hand-written challenge set, and whether the planted issues become visible. |
| `run.py` | The conductor for this step: (1) train on the annotation file, (2) score every clean review, (3) write `fact_feedback_nlp` and `theme_monthly` into the warehouse, (4) evaluate, (5) write the report. |

#### `mining/`: numbers, groups and an early warning scan (step 8)

| File | What it does |
|---|---|
| `segmentation.py` | Groups customers two ways, using only the warehouse: **RFM segments** (recency, frequency, money; named groups such as Champions, Loyal or Hibernating) and **behaviour clusters** (k-means written in plain numpy). It can score how well clusters match the hidden customer types. |
| `eda.py` | Exploratory analysis. A scan looks at every KPI, slice and month, compares each month with that series' own typical level, and reports runs of unusually bad months, with no labels needed. It is then checked against the planted issues and counted for false alarms. |
| `phase2.py` | The conductor: KPI layer, then segments, then the scan, then a Markdown report. |

#### `intelligence/`: from numbers to decisions (step 9)

| File | What it does |
|---|---|
| `join.py` | Builds **one analysis table** that joins each review (with its predicted theme and sentiment) to who wrote it, which order it was about, and whether the customer bought again within 90 days. Everything below reads this table. |
| `risk.py` | **Revenue at risk.** For each complaint theme: (1) compare repeat-purchase rates of customers who raised it with customers who did not complain, adjusting for who they are; (2) the gap is how much less likely they are to return; (3) multiply by how often the theme happens per month, by 12, and by the average order value; (4) give a confidence range. |
| `priority.py` | **Priority score.** Revenue at risk, times the share of mentions that are really negative, times how fixable the problem is; scaled so the top problem is 100. |
| `emerging.py` | **Early warning.** For each theme and slice, week by week: compare this week's count with what was expected from the previous 12 weeks (a Poisson statistical test) and raise an alert when it is far higher. Thin slices are damped so small numbers do not cause false alarms. |
| `recommend.py` | Writes the ranked to-do list: for each problem, the owner and action from `actions.yaml`, the evidence (revenue, trend, active alert), the worst region or channel, and a few real customer quotes. |
| `run.py` | The conductor: join, risk, priority, alerts, recommendations, a check that measured risk ranks themes like the true hidden penalty does, then the report. |

#### `realdata/`: bringing in a real dataset (new)

| File | What it does |
|---|---|
| `olist.py` | **The Olist converter.** (1) `fetch` downloads the eight public files. (2) `build_tables` turns them into the seven tables: one customer per real person (Olist's id changes with every order), 70+ product categories grouped into 12, order value from the item prices, delivery dates and status, reviews with text only, duplicate review ids made unique, all ids upper-cased. Support tickets stay empty and product cost stays empty: nothing is invented. (3) `make_labels` gives every review a sentiment from its own **star rating** and a theme from **Portuguese keyword rules** (accents ignored; rare themes are folded into "general"). (4) `make_annotations` draws the training sample. (5) `prepare` writes everything, including `dataset.json`. |
| `indic.py` | **Real Indian-language benchmark.** Reads the public IndicSentiment reviews (13 Indian languages, every review translated into each) and scores the sentiment model on them: a keyword baseline, the model trained only on the simulated data (zero-shot), and a model trained on real reviews. Held-out reviews are chosen by review, never by row, so a translation of a training review cannot leak into the test. Writes `benchmark.md` and `benchmark.json`. It is reviews only (no orders or themes), so it is a benchmark, not a dashboard dataset. Run with `python -m voicesageai.realdata india`. |
| `__main__.py` | The command-line tool: `python -m voicesageai.realdata fetch`, `prepare` or `build`. `build` also sets the contract override, runs the safe scheduled pipeline and publishes the result. |
| `__init__.py` | Marks the folder as a package. |

#### `ops/`: running it safely (step 10)

| File | What it does |
|---|---|
| `scheduler.py` | A **self-protecting run**. (1) take a lock so only one run happens at a time; (2) run the pipeline in its own new folder so a crash cannot damage the data being served; (3) retry with growing waits if it fails; (4) ask monitoring whether the result looks sane; (5) only then update `current.json` (publish); (6) delete old runs beyond the newest five, never the live one; (7) write every event to `ops.log`. |
| `monitor.py` | The health checks run on each pipeline result: freshness (is one feed far behind?), volume (did rows suddenly drop?), quality (did the rate of quarantined rows rise?), and drift (has the language mix, text length or share of unseen words shifted a lot, measured with a PSI score). It records numbers to compare with next time. |
| `refresh.py` | **Bring the data up to now.** (1) take the current moment, (2) re-run the simulator so the feed ends now, (3) rebuild the annotation sample, (4) call the scheduler. It prints `::step` lines so the dashboard can show progress. This is what the button and the daily task run. |
| `users.py` | Manages sign-in accounts: create, list, change role or department, disable, set a password. Passwords are stored only as salted scrypt hashes and must be at least a minimum length. |
| `keys.py` | The same idea for API keys used by scripts: shown once, only a SHA-256 hash is stored, can be revoked. |
| `demo.py` | One command that builds everything small and ready: generate, annotate, run, publish, and create an admin and a viewer with random passwords shown once. |

#### `api/`: the web service (step 10)

| File | What it does |
|---|---|
| `__main__.py` | Starts the server (`python -m voicesageai.api`). Refuses to listen on a network address if there are no users, so data is never open to the network by accident. Warms the caches at start. |
| `app.py` | **All the web addresses** (`/api/v1/...`) in one place: health, sign-in/out, dimensions, summary, KPIs, themes, priorities, risk, alerts, recommendations, segments, feedback search, issues and their history, exports, admin pages, user management, **data status** and **refresh**. Every analytical address accepts `from` and `to` dates, and department roles are limited to their own themes on the server, not only on screen. It also compresses responses, tells the browser how long to keep files, and remembers values that only change when a new run is published. |
| `auth.py` | Security in front of everything: checks the sign-in token or API key, checks the role has the needed permission for that address, limits requests per minute, locks a user name after five wrong passwords for 15 minutes, writes the audit log, and adds security headers. Sessions last 8 hours and live in memory. |
| `db.py` | Read-only access to the database. Every query uses parameters. If given `current.json`, it re-checks the pointer on each request and **swaps to a newly published run without a restart**. |
| `live.py` | Recomputes revenue at risk, priorities and recommendations **for any date range** the user picks, using the retention gap measured on all history and the volume of the chosen window. Loads the big analysis table once per run and caches results per window. |
| `issues.py` | The issue tracker store (`issues.db`): current status of each problem (pending, in process, resolved) plus an append-only history of who changed what, when, with a note. |
| `refresh_job.py` | Runs the refresh **in a separate process**, tracks its three steps and time, allows only one at a time, stops it after 45 minutes, reports a clear failure message, and warms the caches when it ends. |
| `datasets.py` | **Several datasets behind one web service.** Finds the simulated data and any real dataset next to it, opens each one (database, on-demand intelligence, issue tracker, cache), and gives the rest of the code small stand-ins (`db`, `live`, `store`, `job`) that forward to whichever dataset the current request asked for (header `X-Dataset`). A fixed historic dataset gets a "nothing to refresh" stand-in. |
| `schemas.py` | The exact shape of the API's answers, so the dashboard can rely on them. |
| `__init__.py` | Exposes `create_app`. |

### 2.6 `dashboard/`: the screen people use

Built with React and Recharts, bundled by Vite. The build output goes to `dashboard/dist`, which the API serves.

| File | What it does |
|---|---|
| `package.json`, `package-lock.json` | The list of JavaScript libraries (React 18, Recharts, Vite) with exact versions, and the build commands. The lock file pins every sub-library. |
| `vite.config.js` | Build settings: splits React and charts into their own files, and during development forwards `/api` to the Python server. |
| `index.html` | The empty page the app is mounted into, with the title, colour and icon. |
| `src/main.jsx` | Starts the app inside the theme and toast helpers. |
| `src/App.jsx` | The skeleton: asks for health, user and filter lists **at the same time**, shows the sign-in page or the main layout, builds the side menu from the pages the role may see, holds the date range, and reloads everything when new data is published. Page code for other tabs loads in the background. |
| `src/auth.jsx` | The interactive sign-in page (typed headline, show/hide password, caps-lock warning, shake on error, remembered user name), the sign-out and theme buttons, and the permission helper. |
| `src/api.js` | The one place that talks to the server. Adds the sign-in token, turns errors into messages, **shares identical requests and caches answers for two minutes**, and empties the cache after any change. Also downloads CSV files. |
| `src/state.jsx` | Shared screen state: light/dark theme, pop-up messages, the date range (presets are counted back from the newest data), the list of filters and the "data version" that triggers a reload after a refresh. |
| `src/refresh.jsx` | The **Data through** stamp and the **Refresh data** button with its confirm / progress / done / failed window; checks the status every two seconds while a refresh runs. |
| `src/RangeBar.jsx` | The Period bar: Last 30 days, 6 months, 1 year, All time, or a custom range, with checks and warnings for very short periods. |
| `src/components.jsx` | Reusable parts: loading skeleton, cards, selects, tables with sorting, dialogs (drawn at the page root), status buttons, progress bar, number count-up. |
| `src/charts.jsx` | The glass-style chart tooltip, gradient fills and the small trend line on KPI cards. |
| `src/icons.jsx` | All icons, drawn as small SVG paths (including the new refresh icon). |
| `src/format.js` | Number, rupee (lakh/crore), percentage and month formatting, and the language names with their native script. |
| `src/styles.css` | All the styling: gradient glass look, light and dark themes, full-width layout, phone layout, the cheap-to-draw background, and the refresh window. |
| `src/pages/Overview.jsx` | The first screen: 10 KPI cards, money at risk, sentiment mix, "needs attention now", and issue resolution progress. |
| `src/pages/Kpis.jsx` | Pick a KPI and a slice (region, channel, category...) and see its monthly line. |
| `src/pages/Themes.jsx` | What customers talk about: theme table with share and momentum, and a trend chart for the selected theme. |
| `src/pages/Priorities.jsx` | Problems ranked by priority score, with revenue at risk and its range. |
| `src/pages/Alerts.jsx` | Problems that are growing faster than normal, with dates and strength. |
| `src/pages/Segments.jsx` | Customer groups (RFM and behaviour) and which groups carry the most revenue at risk. |
| `src/pages/Voices.jsx` | The actual reviews, searchable and filterable by theme, sentiment, region, channel, category and any of the 13 languages, shown in the right script (Urdu right-to-left). Private data is already masked. |
| `src/pages/Issues.jsx` | The issue tracker. Everyone sees owner, action and status; **only the department head of the owning department** can set pending / in process / resolved; admins see who resolved what and when. |
| `src/pages/Users.jsx` | Admin only: create accounts, choose a role and department, reset passwords, disable users. |
| `src/pages/Health.jsx` | Admin only: monitoring checks, recent runs and the access log. |
| `dist/` | The built website (generated; rebuild with `npm run build`). |

### 2.7 `warehouse/` SQL folder
Described in 2.5 under "warehouse". These `.sql` files live at the top of the project (not inside `src`) so analysts can open them easily.

### 2.8 `tests/`: the safety net

144 automated checks. They run with `pytest -q`. Most build a small world and the whole pipeline, so some take a minute.

| File | What it proves |
|---|---|
| `conftest.py` | Builds one small clean world once and shares it across tests. |
| `test_contracts.py` | The contract file itself is consistent: every table has a key, types are valid, links point to real tables. |
| `test_generator.py` | The simulated data obeys the contract, is repeatable for the same seed, covers every row in the answer key, planted issues really change the data (P01, P02, P04...), bad experiences reduce repeat purchases, damage is logged and detectable, and it survives any end date (a bug once broke refresh on some dates). |
| `test_multilingual.py` | Every language pack is complete; text is in the right script and detected; vowel signs survive; cleaning does not harm native text; sentiment baseline reads each language; customer language follows state; the feed can end at any moment; the default feed still ends in 2025. |
| `test_text.py` | Text repair, masking of phones and emails (without touching order numbers or prices) and spam scoring. |
| `test_ingestion.py` | Landing copies, hashes and counts correctly, detects tampering, and a missing file leaves no half-made run. |
| `test_cleaner.py` | Clean data passes untouched; repairs are exact and logged; swapped ticket times are restored; unfixable values are emptied, not invented; private data is masked; duplicates and spam are set aside; missing values are not treated as text; a blank required time is quarantined. |
| `test_pipeline.py` | Every row is accounted for; the clean layer meets its contract; recall, precision and privacy against the answer key; each defect type is caught; warehouse tests pass; results are repeatable; a perfectly clean feed gives no false alarms; DuckDB and SQLite build the same warehouse. |
| `test_phase2.py` | KPI definitions are complete; k-means and agreement scores behave; RFM groups follow the rules; the scan finds a planted dip and ignores noise; clusters recover hidden customer types. |
| `test_nlp.py` | Normalisation keeps negation; language detection; negation flips sentiment; annotations are balanced and noisy; the pipeline still works without annotations; sentiment meets the target; topics rediscover planted themes; training is repeatable. |
| `test_intelligence.py` | The Poisson test is correct; alerts fire on a surge and stay quiet otherwise; the retention gap finds a planted difference; every complaint theme has an action; every non-chronic planted issue raises an alert with a short delay; measured risk ranks themes like the true penalty. |
| `test_api.py` | Health, KPI values equal direct database sums, bad inputs are rejected, search cannot inject SQL, filters and paging work, review text has no private data, theme shares add to 100, exports are whitelisted, the API cannot write, and a missing database fails clearly. |
| `test_ops.py` | Monitoring checks, key handling, atomic publishing, retries, held-back runs, locking, sign-in and lock-out, roles, department scoping, issue tracking, user admin, **the refresh button** (admin-only, one at a time, audited, failed, busy, status) and compression and cache headers. |
| `test_realdata.py` | The real-data round: the converter maps a miniature Olist copy into the seven tables correctly; star ratings and keyword rules label reviews; categories are grouped; the contract override works per dataset and the defaults are untouched; Portuguese is recognised and English and Hinglish are not mistaken for it; the whole pipeline runs on the miniature real data; the API serves both datasets without mixing them (regions, languages, dates, currency, exposure mode, no refresh, hidden KPIs). |

---

## Part 3. One review, from birth to dashboard

Follow a single review: *"Delivery was supposed to take 3 days but it took over a week"*, written by a customer in Chennai, in Tamil, on 14 October.

1. **Born** in `generator/simulate.py`. A customer from Tamil Nadu (`world.py` gave her Tamil) placed an order. A planted issue (late delivery in the South) made her delivery late. Her hidden experience score dropped, so she wrote a review. `textgen.py` composed it from `packs/ta.py`, added a typo and an emoji, and the answer key (`ground_truth/feedback_labels.csv`) recorded: *Tamil, negative, delivery_delay*.
2. **Damaged** by `generator/dirty.py`. This time her text got extra spaces and her phone number appeared inside it. The damage was logged in `injected_defects.csv`.
3. **Written** to `data/raw/feedback.csv` by `generator/cli.py`.
4. **Landed** by `ingestion/landing.py`: copied unchanged into `data/landing/<run>/` with a checksum. `loader.py` read it as plain text.
5. **Cleaned** by `quality/cleaner.py` and `quality/text.py`: spaces tidied, phone number replaced by a mask, language written as `ta`. Each change is a line in the audit trail. The Tamil letters were left alone (`test_multilingual.py` checks that).
6. **Checked** by `quality/contract_check.py`: the clean row now satisfies the contract.
7. **Stored** by `warehouse/build.py` and the SQL files: it becomes a row in `fact_feedback` and appears in `v_feedback_enriched` with its date, region (South) and channel.
8. **Read** by `nlp/run.py`: `preprocess.py` normalised the Tamil text and detected `ta`; `models.py` predicted *negative* and *delivery_delay* with a confidence; the result went into `fact_feedback_nlp`.
9. **Counted** by `warehouse/nlp_theme_monthly.sql` and `warehouse/kpi.py`: she adds to the October delivery-delay share and to the negative sentiment rate.
10. **Noticed** by `intelligence/emerging.py`: that week the number of delivery-delay reviews in the South was far above expectation, so an alert was raised. `risk.py` and `priority.py` turned the theme into "revenue at risk" and a rank, and `recommend.py` attached an action for Logistics and her review as one of the quotes.
11. **Published** by `ops/scheduler.py`: after `ops/monitor.py` found nothing odd, `data/current.json` was updated. `api/db.py` noticed the change and started serving the new run, with no restart.
12. **Served** by `api/app.py` after `api/auth.py` checked the viewer's role. The Logistics head sees her review on **Voices** (in Tamil script), the alert on **Alerts**, the problem on **Priorities**, and sets its status on **Issues** (`api/issues.py` records who and when).
13. **Kept fresh** by `ops/refresh.py`, started either by the **Refresh data** button (`api/refresh_job.py`, `dashboard/src/refresh.jsx`) or by the daily Windows task (`scripts/schedule_refresh.ps1`, `scripts/refresh_data.bat`).

---

## Part 4. Words used in this project

| Word | Meaning |
|---|---|
| Contract | A written description of what a table must look like. Data that breaks it is repaired or set aside. |
| Quarantine | Where rows go when they cannot be trusted or repaired; each has a reason. Nothing is deleted silently. |
| Audit trail | The list of every repair the cleaner made. |
| Answer key / ground truth | The true labels and the list of injected defects, known only because the data is simulated. Used to *grade* the system, never to *build* it. |
| Planted issue | A problem hidden in the simulated data on purpose, to see if the system finds it. |
| Landing zone | The locked folder where each incoming feed is kept unchanged. |
| Star schema | A tidy database layout: tables of events (facts, such as orders) linked to descriptive tables (dimensions, such as date or region). |
| KPI | A business number tracked over time (for example on-time delivery rate). |
| Theme | What a review is about (late delivery, damaged packaging, great quality...). |
| Sentiment | Whether a review is positive, neutral or negative. |
| TF-IDF, n-grams | A way to turn text into numbers by counting words and short letter groups, giving more weight to distinctive ones. |
| Revenue at risk | Yearly sales expected to be lost because customers who hit a problem buy less often. |
| Priority score | A 0 to 100 ranking of which problem to fix first. |
| Surge alert | A warning that a problem is being reported far more often than normal. |
| RFM | Recency, frequency, monetary value: a simple way to group customers. |
| Drift | When today's data starts to look different from what the model learned from. |
| Run | One full pass of the pipeline, kept in its own folder. |
| Publish | Pointing `current.json` at a finished run so the dashboard starts using it. |
| Scope | A permission, such as "see review text" or "change issue status". Roles are bundles of scopes. |
| Refresh | Bring the data up to the current date and time and re-run the pipeline. |


#### `decision/`: causal effects, what-if, forecast, root causes, quotes (step 9b)

See README section 4m for what each file does: `causal.py`, `whatif.py`, `forecast.py`, `rootcause.py`, `quotes.py`, `run.py`. The dashboard page is `dashboard/src/pages/Decisions.jsx`.


#### `ask/`: plain-English questions (step 4)

`understand.py` reads a question into a plan (intent, problem, KPI, filters, window); `answer.py` runs the plan for one user against the warehouse. See README section 4n. The page is `dashboard/src/pages/Ask.jsx`; the endpoint is `GET /api/v1/ask`.


#### Production quality (step 5)

`api/sso.py` (single sign-on), `ops/notify.py` (Slack/email alerts), `tests/e2e/test_dashboard.py` (browser tests), `tests/idp_stub.py` (stand-in identity provider), `Dockerfile`, `docker-compose.yml`, `docker-compose.https.yml`, `deploy/Caddyfile`, `docs/examples/notify.json`, `docs/examples/sso.json`. Full table in README section 4o.

`start_voicesageai.bat` (project root): double-click launcher that starts the API and dashboard and opens the browser. See docs/runbook.md section 8b.


`decision/impact.py` (did the fix work?): see README section 4p. Tests: `tests/test_impact.py`.
