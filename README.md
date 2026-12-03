# VoiceSageAI

**AI-powered Customer Voice Intelligence and Business Decision Platform**, built for the (fictional) client
**InsightRetail India**, a multi-category retailer selling Electronics, Fashion, Grocery, Home & Kitchen and
Beauty & Personal Care across India.

VoiceSageAI turns scattered customer feedback (reviews, surveys, social posts, support tickets) into
**prioritised, revenue-linked decisions**: what customers are upset about, which segments and regions are
affected, what it costs, and what to fix first.

> **Documentation policy:** after every completed phase this README is updated with that phase described in
> detail and every new file documented. Sections marked *(planned)* describe the intended design and are
> rewritten with real results when the phase is finished.

---

## Contents
1. [Where things stand](#1-where-things-stand)
2. [Run Phase 1a step by step](#2-run-phase-1a-step-by-step-windows)
   - [2b. Run Phase 1b step by step](#2b-run-phase-1b-step-by-step-windows)
   - [2c. Run Phase 2 step by step](#2c-run-phase-2-step-by-step-windows)
   - [2d. Run Phase 3 step by step](#2d-run-phase-3-step-by-step-windows)
   - [2e. Run Phase 4 step by step](#2e-run-phase-4-step-by-step-windows)
   - [2f. Run Phase 5 step by step](#2f-run-phase-5-step-by-step-windows)
   - [2g. Run Phase 6 step by step](#2g-run-phase-6-step-by-step-windows)
   - [2h. Run the enhancement round step by step](#2h-run-the-enhancement-round-step-by-step-windows)
   - [2i. Run the multilingual and up-to-date feed](#2i-run-the-multilingual-and-up-to-date-feed-step-by-step-windows)
   - [2j. Refresh button, daily schedule and the faster dashboard](#2j-refresh-button-daily-schedule-and-the-faster-dashboard-step-by-step-windows)
   - [2k. Real data (Olist) and the Dataset switch](#2k-run-the-real-data-olist-round-step-by-step-windows)
3. [Phase 0: Foundation (done)](#3-phase-0-foundation-done)
4. [Phase 1a: Synthetic data engine (done)](#4-phase-1a-synthetic-data-engine-done)
   - [4b. Phase 1b: Ingestion, data quality and warehouse (done)](#4b-phase-1b-ingestion-data-quality-and-warehouse-done)
   - [4c. Phase 2: KPI layer, segmentation and issue scan (done)](#4c-phase-2-kpi-layer-segmentation-and-issue-scan-done)
   - [4d. Phase 3: NLP engine (done)](#4d-phase-3-nlp-engine-done)
   - [4e. Phase 4: Integrated customer intelligence (done)](#4e-phase-4-integrated-customer-intelligence-done)
   - [4f. Phase 5: API and dashboard (done)](#4f-phase-5-api-and-dashboard-done)
   - [4g. Phase 6: Hardening (done)](#4g-phase-6-hardening-done)
   - [4h. Enhancement round (done)](#4h-enhancement-round-ranges-departments-issue-tracker-new-ui-done)
   - [4i. Multilingual voices and a feed to now (done)](#4i-multilingual-voices-and-a-feed-that-runs-to-now-done)
   - [4j. Refresh button, scheduled refresh and a faster dashboard (done)](#4j-refresh-button-scheduled-refresh-and-a-faster-dashboard-done)
   - [4k. Real data: the Olist dataset next to the simulated data (done)](#4k-real-data-the-olist-dataset-next-to-the-simulated-data-done)
   - [4l. Better language understanding (step 2)](#4l-better-language-understanding-step-2)
5. [What is next](#5-what-is-next)
6. [Repository layout](#6-repository-layout)
7. [Dependencies and tooling](#7-dependencies-and-tooling)

---

> **New to the project?** `docs/FILE_GUIDE.md` explains every file, step by step, in simple language, and follows one review from creation to dashboard.

## 1. Where things stand
| Phase | Scope | State |
|---|---|---|
| 0 | Foundation: repo, data contracts, KPI dictionary, problem framing | **done** |
| 1a | Synthetic data engine, planted issues, multilingual text, defect injection, contract validator | **done** |
| 1b | Ingestion, semantic data-quality rules, quarantine, PII masking, warehouse (star schema) | **done** |
| 2 | KPI marts, exploratory analytics, customer segmentation | **done** |
| 3 | NLP engine: preprocessing, sentiment, topics and themes | **done** |
| 4 | Integrated intelligence: revenue-at-risk, priority score, emerging-issue detection, recommendations | **done** |
| 5 | API (FastAPI) and dashboard (React) | **done** |
| 6 | Hardening: scheduled runs, monitoring, access control, packaging, runbook, final limitations | **done** |
| 6+ | Enhancements: date ranges, departments and five roles, issue tracker, user admin, redesigned UI | **done** |
| 6++ | Ten more Indian languages in native scripts; feed that runs to the current date and time | **done** |
| 6+++ | Refresh data button, daily scheduled refresh, much faster dashboard, two date-dependent pipeline bugs fixed | **done** |
| 7 | **Real data**: the public Olist dataset (about 100,000 orders, 43,000 written reviews) runs through the same pipeline next to the simulated data; Dataset switch in the dashboard | **done** |

---

## 2. Run Phase 1a step by step (Windows)

Everything below is run in **PowerShell** from the project folder. Total time: about 5 minutes plus install.
Steps were verified in a clean environment (fresh virtualenv, no extra setup).

### Step 0: Prerequisites (one time)
* **Python 3.10 to 3.13; 3.12 is recommended.** Check with `python --version`.
  If missing, install from python.org and tick **"Add python.exe to PATH"** during setup.
  Python 3.14 is very new: its compiled packages are the ones Windows security policies block most often, and this project has not been tested on it.
* Nothing else. No database, no Docker, no internet beyond `pip install`.

### Step 1: Open the project
```powershell
cd D:\VoiceSageAI
```

### Step 2: Create and activate a virtual environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
Your prompt now starts with `(.venv)`. If PowerShell refuses with *"running scripts is disabled"*, run this once
for the current window only, then activate again:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### Step 3: Install dependencies
```powershell
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
pip install -e .
```
* `requirements-dev.txt` pulls in `requirements.txt` (pandas, numpy, pyyaml) plus pytest and ruff.
* `pip install -e .` registers the `voicesageai` package from `src\` so `python -m voicesageai...` works anywhere.

### Step 4: Run the tests (proves the install and the generator are healthy)
```powershell
pytest -q
```
**Expected:** `17 passed` in under 30 seconds on Phase 1a alone (the full suite is `44 passed` since Phase 1b). Any failure means something is wrong with the environment, not
with your data: see [Troubleshooting](#47-troubleshooting).

### Step 5: Generate the dataset
```powershell
python -m voicesageai.generator --out data --seed 42 --scale default --dirty-rate 0.02
```
**Expected (about 1 minute):** one line of JSON with row counts, then the defect count:
```
{"customers": 20120, "products": 532, "orders": 82201, "order_items": 135465, "deliveries": 78320,
 "support_tickets": 8230, "feedback": 18618} | injected defects: 13747
```
This writes about 25 MB into `data\`:
* `data\raw\*.csv`: the **7 source tables**, exactly as a source system would export them (with realistic defects)
* `data\ground_truth\*.csv`: the **answer key** (what was planted, true labels, injected defects). The product
  never reads these; they exist so later phases can be scored.

Running the same command again produces byte-identical files. Compare `data\ground_truth\manifest.json`
(`raw_sha256_16`) to confirm.

Useful variations:
```powershell
python -m voicesageai.generator --out data --scale small               # 3,000 customers, about 2 seconds
python -m voicesageai.generator --out data --dirty-rate 0              # perfectly clean feed
python -m voicesageai.generator --out data --seed 7                    # a different (but reproducible) world
```

### Step 6: Produce the evidence report (measured results)
```powershell
python scripts\profile_synthetic_data.py
```
**Expected (about 30 seconds):** `wrote docs/data_profile.md`. Open that file: it shows the base rates, whether
each planted issue is visible in the data, and how many injected defects the contract check catches.

### Step 7: Look at the data
In PowerShell, quick peeks:
```powershell
Get-Content data\raw\feedback.csv -TotalCount 5 -Encoding UTF8
Get-Content data\ground_truth\planted_issues.csv -Encoding UTF8
```
Or in Python (recommended, because the text is multilingual):
```python
import pandas as pd

fb = pd.read_csv("data/raw/feedback.csv")
lab = pd.read_csv("data/ground_truth/feedback_labels.csv")
df = fb.merge(lab[["feedback_id", "true_sentiment", "true_theme"]], on="feedback_id")
print(df[["language", "feedback_text", "true_sentiment", "true_theme"]].sample(8, random_state=1).to_string())
```
> Opening the CSVs directly in Excel can show Hindi text as garbage. Use *Data > From Text/CSV* and choose
> **UTF-8 (65001)**, or open the files in VS Code.

### Step 8 (optional): Lint
```powershell
ruff check src tests scripts
ruff format --check src tests scripts
```
**Expected:** `All checks passed!` and `22 files already formatted`.

### macOS / Linux equivalent
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pip install -e .
pytest -q
python -m voicesageai.generator --out data --seed 42 --scale default --dirty-rate 0.02
python scripts/profile_synthetic_data.py
```
`make test`, `make generate`, `make profile`, `make lint` wrap the same commands (needs `make`; on Windows just
use the commands above).

---

## 2b. Run Phase 1b step by step (Windows)

Phase 1b takes the dirty feed from Phase 1a and turns it into trustworthy tables plus a star-schema warehouse.
It runs in **PowerShell** from the project folder and takes about 15 seconds on the default dataset.

### Step 1: Activate the environment and install the new dependency
Phase 1b adds one package, **DuckDB** (the warehouse engine). It is listed in `requirements.txt`.
```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -e .
```
If DuckDB cannot be installed or imported on your machine (a Windows security policy can block compiled
packages), nothing is lost: add `--engine sqlite` to the pipeline command in Step 4. SQLite ships with Python and
the warehouse SQL is written to run identically on both.

### Step 2: Run the tests
```powershell
pytest -q
```
**Expected:** `44 passed` (17 from Phases 0 and 1a plus 27 new) in under a minute.
One test (`test_both_engines_build_the_same_warehouse[duckdb]`) is skipped automatically if DuckDB is missing.

### Step 3: Make sure the raw feed exists
You need `data\raw\*.csv` and `data\ground_truth\injected_defects.csv` from Phase 1a. If you deleted them:
```powershell
python -m voicesageai.generator --out data --seed 42 --scale default --dirty-rate 0.02
```

### Step 4: Run the pipeline (one command)
```powershell
python -m voicesageai.pipeline --raw data\raw --out data --truth data\ground_truth
```
`--truth` is optional. It only lets the pipeline *score itself* against the answer key; the cleaning never reads it.
**Expected output** (the run id is the UTC time of the run; row counts are for seed 42, default scale):
```text
run 20261024T093012Z | engine=duckdb
  customers        in= 20,120 clean= 20,000 quarantined=   120
  products         in=    532 clean=    532 quarantined=     0
  orders           in= 82,201 clean= 81,064 quarantined= 1,137
  order_items      in=135,465 clean=132,805 quarantined= 2,660
  deliveries       in= 78,320 clean= 77,549 quarantined=   771
  support_tickets  in=  8,230 clean=  8,181 quarantined=    49
  feedback         in= 18,618 clean= 17,884 quarantined=   734
  clean-contract violations: 0
  warehouse tests: 59/59 passed   (70/70 since Phase 2, which adds KPI tests)
  vs answer key: recall=100.00% false-positive rows=0 pii leaks=0
  report: data\processed\run_20261024T093012Z\dq_report.md
```
Read it as: every input row is either `clean` or `quarantined` (they always add up), the clean layer has **zero**
contract violations, all 59 warehouse tests pass, and against the answer key every injected defect was caught with
no good row touched and no phone number or e-mail address left in any text.

Useful options: `--engine auto|duckdb|sqlite` (default `auto`), `--run-id NAME` (default: UTC timestamp; a run
id can be used only once, because landed runs are immutable).

### Step 5: Read the data-quality report
```powershell
notepad data\processed\run_*\dq_report.md
```
(If several runs exist, open the one you want; `data\processed\LATEST` contains the newest run id.) The report has
six sections: row reconciliation, contract pass rate before and after, quarantine by reason, the audit-trail
summary, the score against the answer key, and the warehouse tests. A committed example from the seed-42 run is in
`docs\data_quality_report.md`.

### Step 6: Ask the warehouse some business questions
```powershell
python scripts\query_warehouse.py
```
It prints five example answers: on-time and return rate, late-delivery % by region (East stands out: that is
planted issue P01), average rating by category (Fashion lowest: planted size-fit problem), feedback volume by
language and source, and ticket resolution time by issue category (Refund/Return slowest: planted issue P02).
To write your own SQL, open `data\warehouse.duckdb` with any DuckDB client, or from Python:
```powershell
python -c "import duckdb; print(duckdb.connect('data/warehouse.duckdb', read_only=True).sql('select * from v_feedback_enriched limit 5').df())"
```

### Step 7: Inspect what was rejected and what was repaired
```powershell
# Which rules rejected which rows?
Import-Csv data\quarantine\run_*\orders.csv | Group-Object dq_rule | Select-Object Count, Name

# Every repair, null-out, mask and rejection, one line each:
Import-Csv data\processed\run_*\audit_trail.csv | Group-Object rule, action | Select-Object Count, Name | Sort-Object Count -Descending
```
Quarantined rows keep their **original** values plus `dq_rule` and `dq_detail`, so a data owner can fix them
at the source and resubmit.

### Troubleshooting Phase 1b
| Symptom | Cause and fix |
|---|---|
| `ModuleNotFoundError: No module named 'duckdb'` or a DLL / Application Control error mentioning duckdb | DuckDB is a compiled package and your policy blocks it. Run with `--engine sqlite` (output is `data\warehouse.sqlite`); everything else is identical. Or see 4.7.1. |
| `FileExistsError: landing run already exists` | You re-used a `--run-id`. Landed runs are immutable by design. Pick another id or omit `--run-id`. |
| `FileNotFoundError: missing source file for contract table 'orders'` | `data\raw` is incomplete. Re-run Phase 1a Step 5. Nothing partial is left behind. |
| `RuntimeError: ... contract violations remain / warehouse data tests failed` | The pipeline refuses to publish bad data. The message says which gate failed; open the newest `dq_report.md`. This should never happen on the supplied generator output; if it does after you changed a contract or rule, the report shows the cause. |
| `PermissionError` on `data\warehouse.duckdb` | Another program (a DuckDB shell, a notebook) has the file open. Close it and re-run: the warehouse is rebuilt from scratch every run. |
| Disk space | Each run copies the raw feed into `data\landing\run_*` (about 20 MB at default scale). Delete old `run_*` folders under `data\landing`, `data\processed`, `data\quarantine` whenever you like. |

---

## 2c. Run Phase 2 step by step (Windows)

Phase 2 is part of the same pipeline command. There is nothing new to install.

### Step 1: Run the tests
```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
pytest -q
```
**Expected:** `54 passed` in about a minute (44 from earlier phases plus 10 new; the Phase 2 integration tests
generate the full default dataset, so they take 25 to 30 seconds).

### Step 2: Run the pipeline
```powershell
python -m voicesageai.pipeline --raw data\raw --out data --truth data\ground_truth
```
**Expected output** (the lines after the Phase 1b ones are new; run id and paths differ):
```text
  clean-contract violations: 0
  warehouse tests: 70/70 passed
  vs answer key: recall=100.00% false-positive rows=0 pii leaks=0
  phase 2: 3,383 KPI cells | 18,605 customers segmented | 14 issue episodes
           planted issues recovered by the scan: 4/9 | cluster ARI=0.166
  eda report: data\processed\run_<id>\eda_report.md
```
The 70 warehouse tests are the 59 from Phase 1b plus 11 that check the KPI layer against direct computation.

### Step 3: Read the analytics report
```powershell
notepad data\processed\run_*\eda_report.md
```
Four parts: headline KPIs (all time and last six months), KPIs by dimension, customer segments, and the issue
scan with its score against the planted issues. A committed example from seed 42 is `docs\eda_report.md`.

### Step 4: Query the KPI layer and the segments
```powershell
python scripts\query_warehouse.py
```
Now prints eight answers, including the monthly on-time rate by region (East drops from about 91% to about 80%
during March to June 2025, then recovers: planted issue P01), the RFM segments with their share of revenue, and the
episodes found by the scan. Your own SQL: `SELECT * FROM kpi_monthly WHERE kpi = 'csat' AND dimension = 'region'`
in any DuckDB client against `data\warehouse.duckdb`.

### Step 5: Files written per run (in `data\processed\run_<id>\`)
`kpi_monthly.csv` (the semantic layer as a flat file for BI tools), `customer_segments.csv`, `kpi_episodes.csv`,
`eda_report.md`.

### Troubleshooting Phase 2
| Symptom | Cause and fix |
|---|---|
| `warehouse data tests failed` after you edited `contracts/kpi_definitions.yaml` | A KPI no longer matches direct computation from the facts. Open `dq_report.md` section 6 to see which `kpi:` test failed. |
| Many KPI cells are blank | They are suppressed on purpose: fewer than 30 observations (`min_cell_n` in `kpi_definitions.yaml`). |
| Segmentation differs between machines | It should not: k-means is seeded (`seed=42`) and uses numpy only. A different dataset (seed, scale) naturally gives different segments. |

---

## 2d. Run Phase 3 step by step (Windows)

Phase 3 adds scikit-learn and one extra command (to create the simulated annotation sample the models train on).

### Step 1: Install the new dependency
```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
This installs **scikit-learn** (it brings scipy and joblib). If you skip it, the pipeline still runs and prints
`phase 3: skipped: scikit-learn is not installed`.

### Step 2: Run the tests
```powershell
pytest -q
```
**Expected:** `65 passed` in about two minutes (54 from earlier phases plus 11 new NLP tests).

### Step 3: Create the annotation sample (once)
```powershell
python -m voicesageai.nlp.annotate --truth data\ground_truth --out data\annotations --n 4000 --noise 0.04
```
**Expected:** `wrote 4,000 annotations to data\annotations\annotations.csv (noise 4%)`. This simulates human
labelling: a stratified sample with 4% of labels deliberately wrong. Only these labels are used for training.

### Step 4: Run the pipeline
Delete the previous run first if you reuse a run id (landing runs are immutable); or leave out `--run-id`.
```powershell
python -m voicesageai.pipeline --raw data\raw --out data --truth data\ground_truth
```
**Expected** (new or changed lines; ids and paths differ):
```text
  warehouse tests: 78/78 passed
  phase 2: 3,959 KPI cells | 18,605 customers segmented | 14 issue episodes
  phase 3: NLP trained on 3,963 annotations | held-out sentiment macro-F1=0.9963 | challenge-set accuracy=0.85 | topics recovered 10/10
```
The pipeline now takes about two to three minutes (NMF topic discovery at several topic counts is the slow part).

### Step 5: Read the NLP report
```powershell
notepad data\processed\run_*\nlp_report.md
```
Five parts: predictions, held-out evaluation (overall, by language, sarcastic, unseen wording, confidence
calibration), the independent challenge set, whether each planted issue is visible in the predicted themes, and the
unsupervised topic recovery. Committed examples: `docs\nlp_report.md` (this report for seed 42) and `docs\model_card.md`.

### Step 6: Query the new tables
```powershell
python
>>> import duckdb; c = duckdb.connect("data/warehouse.duckdb", read_only=True)
>>> c.sql("SELECT year_month, ROUND(100*share,1) AS pct FROM theme_monthly WHERE dimension='overall' AND theme='refund_delay' ORDER BY 1").show()
>>> c.sql("SELECT sentiment, COUNT(*) FROM fact_feedback_nlp GROUP BY 1").show()
```
The first query shows the refund-delay share rising from mid-2025 (planted issue P02).

### Files written per run (in `data\processed\run_<id>\`)
`feedback_nlp.csv` (a prediction per feedback row), `theme_monthly.csv` (KPI 5), `nlp_report.md`,
`models\nlp_models.joblib` and `models\nlp_model_meta.json`.

### Troubleshooting Phase 3
| Symptom | Cause and fix |
|---|---|
| `phase 3: skipped: no annotation file` | Run Step 3 first, or pass `--annotations <file>`. |
| `phase 3: skipped: scikit-learn is not installed` | `pip install -r requirements.txt` in the activated venv. |
| `landing run already exists` | You reused `--run-id`. Pick a new id or delete that run's folders under `data\landing`, `data\processed`, `data\quarantine`. |
| Numbers differ slightly from this README | Results are seeded, but a different scikit-learn version can shift decimals. The pass/fail thresholds in the tests have headroom. |

---

## 2e. Run Phase 4 step by step (Windows)

Phase 4 runs inside the same pipeline command, after Phase 3. It needs the annotation file from Phase 3 (Step 3 of 2d) because it reads the NLP tables. One new package is declared (`scipy`), and it is already installed as a scikit-learn dependency.

### Step 1: Update dependencies and run the tests
```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -q
```
**Expected:** `74 passed` in about two to three minutes (65 earlier plus 9 new).

### Step 2: Make sure the annotation sample exists (once)
```powershell
python -m voicesageai.nlp.annotate --truth data\ground_truth --out data\annotations --n 4000 --noise 0.04
```

### Step 3: Run the pipeline
Use a new run id (landing runs are immutable) or leave `--run-id` out.
```powershell
python -m voicesageai.pipeline --raw data\raw --out data --truth data\ground_truth
```
**Expected** (new line; ids and paths differ; the run takes about three minutes):
```text
  warehouse tests: 87/87 passed
  phase 4: top priority 'Slow refund' | revenue at risk INR 1,343,358/yr | 93 surge alerts (planted issues alerted 9/9, median lag 16.0 days, 16 false)
```
The 87 warehouse tests are the 78 from Phase 3 plus 9 that check the Phase 4 tables.

### Step 4: Read the intelligence report
```powershell
notepad data\processed\run_*\intelligence_report.md
```
Four parts: the priority list, revenue at risk with confidence intervals, the surge alerts scored against the planted issues, and ten ranked recommendations each with owner, action, evidence and real customer quotes. A committed example is `docs\intelligence_report.md`.

### Step 5: Ask the new tables questions
```powershell
python
>>> import duckdb; c = duckdb.connect("data/warehouse.duckdb", read_only=True)
>>> c.sql("SELECT rank, label, priority_score, rar_annual FROM priority_scores ORDER BY rank").show()
>>> c.sql("SELECT theme, dimension, member, alert_date, observed, expected FROM emerging_alerts WHERE theme = 'app_crash' ORDER BY alert_date").show()
>>> c.sql("SELECT segment, SUM(rar_annual) FROM revenue_at_risk_segment GROUP BY 1 ORDER BY 2 DESC").show()
```
The second query shows the app-crash alert firing in August 2025 (planted issue P04), first for all customers and then for the App channel.

### Files written per run (in `data\processed\run_<id>\`)
`intelligence_report.md`, `recommendations.csv`, `priority_scores.csv`, `revenue_at_risk.csv`, `emerging_alerts.csv`. The same five tables are in the warehouse (`recommendations`, `priority_scores`, `revenue_at_risk`, `revenue_at_risk_segment`, `emerging_alerts`).

### Troubleshooting Phase 4
| Symptom | Cause and fix |
|---|---|
| `phase 4: skipped: needs the Phase 3 NLP step` | No annotation file or scikit-learn missing; follow 2d first. |
| `ModuleNotFoundError: scipy` | `pip install -r requirements.txt`. |
| Revenue at risk is 0 for a theme | Fewer than 30 treated orders or 100 reference orders, so the gap is not estimated; this is deliberate. |
| Too many or too few alerts after you edit `emerging.py` | Thresholds (`alpha`, `alpha_4w`, `min_ratio`) trade detection against false alarms; the report scores both against the planted issues. |

---

## 2f. Run Phase 5 step by step (Windows)

Phase 5 puts a web application on top of the warehouse. You do **not** need Node.js: the dashboard is already built (`dashboard\dist`) and the Python API serves it.

### Step 1: Install the new packages and run the tests
```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
```
`requirements-dev.txt` pulls in `requirements.txt`, which now includes **fastapi** and **uvicorn** (plus **httpx**, used only by the tests).
**Expected:** `86 passed` in about three to four minutes (74 earlier plus 12 new API tests).

### Step 2: Make sure a warehouse exists
If you have already run the pipeline (Phases 3 and 4 need the annotation file) there is a `data\warehouse.duckdb`. If not:
```powershell
python -m voicesageai.nlp.annotate --truth data\ground_truth --out data\annotations --n 4000 --noise 0.04
python -m voicesageai.pipeline --raw data\raw --out data --truth data\ground_truth
```

### Step 3: Start the application
```powershell
python -m voicesageai.api --db data\warehouse.duckdb
```
**Expected:** `VoiceSageAI on http://127.0.0.1:8000  (API docs: /docs)`. Leave this window open.
Close any other program that has the warehouse open (a DuckDB client, a running pipeline): DuckDB allows only one writer or many readers, not both.

### Step 4: Open the dashboard
Browse to **http://127.0.0.1:8000**. Eight tabs: Overview, KPIs, Themes, Priorities, Alerts, Actions, Segments, Voices. It works on a phone-width window too.
The interactive API documentation is at **http://127.0.0.1:8000/docs** (try any endpoint from the page).

### Step 5: Call the API directly (optional)
```powershell
curl http://127.0.0.1:8000/api/v1/health
curl "http://127.0.0.1:8000/api/v1/kpis/avg_rating?dimension=region&member=East"
curl "http://127.0.0.1:8000/api/v1/feedback?theme=app_crash&limit=3"
```

### Step 6 (only if you change the dashboard code)
Needs Node.js 18 or newer.
```powershell
cd dashboard
npm install
npm run dev        # live-reload dashboard on http://localhost:5173, forwards /api to port 8000
npm run build      # rebuild dashboard\dist
```
Keep the API running in another window while using `npm run dev`.

### Troubleshooting Phase 5
| Symptom | Cause and fix |
|---|---|
| `warehouse not found ... run the pipeline first` | Run Step 2, or pass the right path with `--db`. |
| `IO Error: Could not set lock on file` | Another program has the warehouse open. Close it (or stop a running pipeline) and restart. |
| The page says "Could not load data" | The API is not running or crashed; look at the PowerShell window. |
| Header says "Data incomplete: ..." | The warehouse was built without the NLP/intelligence steps; run Step 2 with the annotation file. |
| Port 8000 is taken | Add `--port 8010` and browse to that port. |
| Blank page after you edited dashboard code | You ran `npm run dev` without the API, or did not run `npm run build`. |

---

## 2g. Run Phase 6 step by step (Windows)

### Step 1: Update, lint and test
```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
```
Expected: 108 passed (the whole run takes about five minutes).

### Step 2: The one-command demo (fastest way to see everything)
```powershell
python -m voicesageai.ops.demo --data demo_data --scale small
```
It generates a small world, simulates annotations, runs the guarded pipeline, publishes it and prints a user name and random password for an **admin** and a **viewer** user (shown once). Then start the app with the command it prints, for example:
```powershell
python -m voicesageai.api --db demo_data\current.json --users demo_data\users.json
```
Open http://127.0.0.1:8000 and sign in with the user name and password. The small demo proves the plumbing; its metrics are not meaningful (see `docs/limitations.md`).

### Step 3: Use your real default-scale data
```powershell
python -m voicesageai.generator --out data --seed 42 --scale default --dirty-rate 0.02
python -m voicesageai.nlp.annotate --truth data\ground_truth --out data\annotations
python -m voicesageai.ops.scheduler --raw data\raw --data data --truth data\ground_truth --annotations data\annotations\annotations.csv
```
Exit code 0 means published. Check it with `echo $LASTEXITCODE`. (2 = held back by monitoring, 1 = failed, 3 = another run active.)

### Step 4: Create users and start the secured app
```powershell
python -m voicesageai.ops.users create --username sayak --role admin
python -m voicesageai.ops.users create --username maya --role analyst
python -m voicesageai.ops.users list
python -m voicesageai.api --db data\current.json
```
`create` asks for the password (typed hidden, at least 10 characters). Roles: **viewer**, **analyst**, **admin**, **dept_user** and **dept_head** (the last two need `--department`; see 2h). Open http://127.0.0.1:8000 and sign in with the user name and password; the session lasts 8 hours or until you press Sign out.
Other commands: `set-password --username X`, `disable --username X`, `enable --username X`. Five wrong passwords lock a user name for 15 minutes. Passwords are stored only as salted scrypt hashes in `data\users.json`. With no users file (and no API keys) the API runs open and refuses any host except 127.0.0.1.
API keys still exist for scripts (`python -m voicesageai.ops.keys create --name job --role viewer`, sent as `Authorization: Bearer vsk_...`); people do not need them.

### Step 5: Read the monitoring report
`data\runs\<run id>\processed\run_<run id>\monitoring_report.md`, or the **Health** tab (admin). An example is in `docs/monitoring_report.md`.

### Step 6: Schedule it daily
See `docs/runbook.md` section 7 (`schtasks` command).

### Step 7 (optional): Docker
```powershell
docker compose build
docker compose run --rm api python -m voicesageai.ops.users create --username admin --role admin
docker compose up -d api
```
The Docker files were written but **not run** by the author (no Docker was available). Report any build error.

### Troubleshooting Phase 6
| Symptom | Cause and fix |
|---|---|
| Scheduler exit code 3 | Another run holds `data\.lock`; wait, or delete a lock older than 6 hours (it is taken over automatically). |
| Scheduler exit code 2 | Monitoring ALERT; read `monitoring_report.md`, fix, or re-run with `--force` once you have checked. |
| `Refusing to listen on ... without any users` | You used `--host 0.0.0.0` with no users file. Create a user first. |
| "wrong user name or password" | Check both; after five failures the user name is locked for 15 minutes ("too many wrong passwords"). An admin can reset with `set-password`. |
| 429 responses | More than 120 requests a minute for one key (`contracts/access.yaml`). |
| API shows old data after a run | Check `data\current.json` changed; the API reopens within a request or two. |

---

## 2h. Run the enhancement round step by step (Windows)

This round added date ranges on every page, departments and five roles, an issue tracker, user administration from the browser, and a redesigned dashboard (gradient, glass effect, light and dark mode).

### Step 1: Update, lint and test
```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
ruff check src tests
pytest -q tests --ignore=tests\test_api.py --ignore=tests\test_ops.py
pytest -q tests\test_api.py
pytest -q tests\test_ops.py
```
Expect 111 tests to pass in total. The dashboard is already built in `dashboard\dist`; you only need Node if you change dashboard code (`cd dashboard; npm install; npm run build`).

### Step 2: Create the first admin (once) and a few department people
```powershell
python -m voicesageai.ops.users create --username sayak --role admin
python -m voicesageai.ops.users create --username raj --role dept_head --department "Logistics" --full-name "Raj Mehta"
python -m voicesageai.ops.users create --username dev --role dept_user --department "Logistics" --full-name "Dev Rao"
python -m voicesageai.ops.users list
```
Each `create` asks for a password (hidden, at least 10 characters). After the first admin exists, you can add everyone else from the browser (Users tab) instead.

### Step 3: Start the app and sign in
```powershell
python -m voicesageai.api --db data\current.json
```
Open http://127.0.0.1:8000 and sign in with the user name and password. Press the sun/moon button (top right) to switch light and dark mode; the choice is remembered.

### Step 4: Try each of the nine changes
1. **Date ranges**: the bar under the title offers Last 30 days, Last 6 months, Last 1 year, All time and Custom (pick two dates). It applies to every page and to CSV downloads. Periods count back from the newest data in the warehouse (31 Dec 2025 for the demo data), not from today.
2. **Create users**: sign in as admin, open Users, press Add user, choose User, Admin, Department User, Department Head (or Analyst), and a department for the department roles. Edit changes role, department or name; Password resets it; Disable blocks sign-in at once.
3. **Look and feel**: gradient, glass cards, animated background, sortable tables, count-up numbers, toasts.
4. **Full-width layout**: the content fills the screen at 1920x1080 (sidebar 288 px, content fluid). On phones the sidebar becomes a slide-in menu.
5. **Dark and light mode**: the toggle on every page and on the login page.
6. **Resolution record**: open Issues as admin. Each issue shows its status, who resolved it, when, and a note; the log below lists every status change.
7. **Department head actions**: sign in as `raj`, open Issues, and set an issue (only those of Logistics) to Pending, In process or Resolved, with an optional note.
8. **Department scoping**: sign in as `raj` or `dev`. Only Overview, Themes, Priorities, Alerts, Voices and Issues appear, and they show only that department's issues. Company-wide KPIs and Segments return 403 for these roles. `dev` can look but not change statuses.
9. **Interactive login**: typed headline, drawn voice wave, cursor spotlight, floating labels, caps-lock warning, show/hide password, remembered user name, shake on a wrong password.

### Step 5: Download data for a period
Press Download on any page, or call the API:
```powershell
curl "http://127.0.0.1:8000/api/v1/export/priority_scores.csv?from=2025-07-01&to=2025-12-31" -H "Authorization: Bearer <token>"
```

### Troubleshooting
| Symptom | Fix |
|---|---|
| "department roles need a department" | Pick a department when you create a Department User or Head. |
| Department head sees "that issue belongs to another department" | By design; only the owning department changes an issue. |
| Admin cannot change an issue's status | By design; admins review, department heads resolve. |
| Admin cannot disable or demote their own account | Blocked (409) so the system always keeps an admin. Use another admin. |
| Numbers for "Last 30 days" differ slightly from the pipeline report | The report uses a 6-month window; ranges recompute live from that window. |

---

## 2i. Run the multilingual and up-to-date feed step by step (Windows)

This round added customer voices in ten more Indian languages, each in its own script, and a feed that runs up to the current date and time.

### Step 1: Lint and test
```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
ruff check src tests
pytest -q tests\test_multilingual.py
pytest -q tests --ignore=tests\test_api.py --ignore=tests\test_ops.py
pytest -q tests\test_api.py
pytest -q tests\test_ops.py
```

### Step 2: Bring the data up to now (one command)
```powershell
python -m voicesageai.ops.refresh --engine sqlite
```
This generates the feed through this minute (`--end today`), rebuilds the annotation sample, and runs the scheduled pipeline (retries, monitoring, atomic publish). `--engine sqlite` avoids DuckDB, which some Windows security policies block (see 4.7.1); drop it if DuckDB works for you. It takes a few minutes. Exit code 0 means published; 2 means monitoring held the run back (read `data\processed\run_*\monitoring_report.md`, then re-run with `--force` once you have checked).

Run it again at any time to move the data forward to the new current moment. Each refresh replaces `data\raw`, so history is regenerated (same seed, same world) and ends at the new time.

### Step 3: Start the app and look at the new languages
```powershell
python -m voicesageai.api --db data\current.json
```
Open http://127.0.0.1:8000, then:
* **Voices** tab: the Language filter lists English, Hinglish, Hindi and the ten new languages by name and script. Pick one and the reviews appear in their own script (Urdu reads right to left).
* **Period bar**: the newest date is now today's date, so Last 30 days means the last 30 days.
* **Alerts / Priorities**: the new 2026 issues are visible (card payment timeouts in February, monsoon delivery delays in South in August to September, and two ongoing ones in October: damaged Electronics packaging in the West and spoiled Grocery in the North).

### Other options for the generator and refresh
```powershell
python -m voicesageai.generator --out data --seed 42 --scale default --dirty-rate 0.02 --end today
python -m voicesageai.generator --out data --end 2026-06-30
python -m voicesageai.generator --out data
```
`--end scenario` (the default of the generator alone) stops at 31 Dec 2025, which is what the automated tests use. A fixed `--end YYYY-MM-DD` reproduces a past moment exactly.

### Troubleshooting
| Symptom | Fix |
|---|---|
| `ImportError: DLL load failed while importing _duckdb ... Application Control policy` | Add `--engine sqlite` to the refresh, then start the API again; see 4.7.1 for other options. |
| Scripts show as boxes in the browser | Install a font for that script (Windows includes Nirmala UI for all Indian scripts). |
| Exit code 2 from refresh | Monitoring held the run back; read the report, then use `--force` if the change is expected. |
| Many "future date" rows in the quarantine | The cut-off is the run date (`as_of: today` in `contracts\dq_policy.yaml`); check the PC clock and time zone. |

---

## 2j. Refresh button, daily schedule and the faster dashboard step by step (Windows)

This round added a **Refresh data** button to the dashboard, a ready-made daily scheduled task, and removed the slowness in the charts and page loading.

### Step 1: Lint and test
```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
ruff check src tests
pytest -q tests\test_generator.py tests\test_cleaner.py tests\test_multilingual.py
pytest -q tests\test_ops.py
pytest -q tests\test_api.py
pytest -q tests\test_phase2.py tests\test_intelligence.py tests\test_pipeline.py tests\test_nlp.py
```

### Step 2: Start the dashboard
```powershell
python -m voicesageai.api --db data\current.json
```
Open http://127.0.0.1:8000 and sign in as an **admin**. Press **Ctrl+F5** once so the browser drops the old build.

### Step 3: Use the Refresh data button
1. At the top right you now see **Data through 29 Oct 2026** and **Updated ...** (when the data was last published), then the **Refresh data** button. Only admins see the button; everyone sees the stamp.
2. Click **Refresh data**, read the note, click **Refresh now**.
3. A progress window shows three steps (collecting new feedback, preparing the evaluation sample, cleaning/scoring/building the warehouse). It takes a few minutes. **Hide** it and keep working: the button shows `Refreshing 1:24`.
4. When it is done a message says *Data updated through <date>*. The period bar, every chart and every number move to the new data by themselves; you do not reload the page.
5. If something goes wrong, the window shows the reason and the last log lines, and the dashboard keeps showing the previous data. **Try again** is offered.

### Step 4: Refresh automatically every day (Windows Task Scheduler)
```powershell
cd D:\VoiceSageAI
.\scripts\schedule_refresh.ps1                  # every day at 06:00
.\scripts\schedule_refresh.ps1 -Time 18:30      # or choose a time
```
If PowerShell refuses to run the script: `Set-ExecutionPolicy -Scope Process Bypass`, then run it again. The same thing without the helper:
```powershell
schtasks /Create /TN "VoiceSageAI Daily Refresh" /TR "D:\VoiceSageAI\scripts\refresh_data.bat" /SC DAILY /ST 06:00 /F
```
Useful commands:
```powershell
schtasks /Run /TN "VoiceSageAI Daily Refresh"                 # run it now
schtasks /Query /TN "VoiceSageAI Daily Refresh" /V /FO LIST   # last run time and result
Get-Content data\refresh_task.log -Tail 30                    # what it printed
.\scripts\schedule_refresh.ps1 -Remove                       # delete the task
```
The task runs `scripts\refresh_data.bat` (SQLite engine; `refresh_data.bat duckdb` for DuckDB) while you are signed in to Windows. A running dashboard picks the new data up by itself, with no restart.

### Troubleshooting
| Symptom | Fix |
|---|---|
| No Refresh data button | Only admins see it. Sign in as an admin, and press Ctrl+F5 to load the new build. |
| "Another refresh ... is already running" | The scheduled task or another click is running. Wait a few minutes. |
| "The refresh stopped before it finished" | Open `data\refresh_task.log` (scheduled) or press **Try again** and read the log lines in the window. The previous data stays in place. |
| Exit code 2 from the scheduled task | Monitoring held the new run back (an unusual change). Read `data\monitoring`, then run `python -m voicesageai.ops.refresh --engine sqlite --force` if the change is expected. |
| Dashboard still feels slow | Press Ctrl+F5. Then in Chrome or Edge open Settings, System, and switch on "Use graphics acceleration when available". |

---

## 2k. Run the real-data (Olist) round step by step (Windows)

This round added a **real, public dataset** (the Olist Brazilian marketplace: about 100,000 real orders and 43,000 written customer reviews, 2016 to 2018) that runs through the same pipeline **next to** the simulated data. In the dashboard a **Dataset** box lets you switch between them. The two are never mixed: every number you see comes from exactly one dataset.

### Step 1: Lint and test
```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
ruff check src tests
pytest -q tests\test_realdata.py
pytest -q tests\test_api.py tests\test_ops.py
pytest -q tests\test_multilingual.py tests\test_text.py tests\test_nlp.py tests\test_cleaner.py
pytest -q tests\test_phase2.py tests\test_intelligence.py tests\test_pipeline.py tests\test_generator.py tests\test_contracts.py tests\test_ingestion.py
```
`tests\test_realdata.py` builds a miniature copy of the Olist files, converts them, runs the full pipeline and starts the API with both datasets (it takes about two minutes).

### Step 2: Build the real dataset (one command)
```powershell
python -m voicesageai.realdata build
```
What it does, in order: (1) **fetch** downloads the eight Olist files (about 65 MB) into `data_real\olist_source\` if they are not already there (they were already downloaded for you, so this is skipped); (2) **prepare** converts them into the seven raw files the pipeline reads, plus the training sample and the evaluation key; (3) runs the whole pipeline (landing, cleaning, warehouse, NLP, intelligence, monitoring) and publishes it. Expect roughly 5 to 10 minutes and a lot of CPU while it runs. At the end it prints `pipeline: {'status': 'published', ...}`.

Separate steps, if you want them one at a time:
```powershell
python -m voicesageai.realdata fetch      # download only
python -m voicesageai.realdata prepare    # convert only (writes data_real\raw, ground_truth, annotations, dataset.json)
python -m voicesageai.realdata build --engine sqlite    # use SQLite instead of DuckDB
```

### Step 3: Start the dashboard with both datasets
```powershell
python -m voicesageai.api --db data\current.json
```
The server finds `data_real\current.json` by itself (any folder next to `data\` that has a `dataset.json` and a `current.json`). Open http://127.0.0.1:8000, sign in (the same users as before), press **Ctrl+F5** once, and use the **Dataset** box at the top of the left menu:
* **Simulated · InsightRetail India**: the system-generated data, in Indian rupees, 13 languages, with the Refresh data button.
* **Real · Olist (Brazil)**: the real data, in Brazilian reais (R$), Portuguese, with a green **Real data** tag. There is no Refresh button (it is a fixed historic extract) and the stamp says *Fixed historic extract*.
The choice is remembered in the browser. The licence credit for Olist is shown in the Dataset box. The real dataset is hidden unless you start the API with `--with-real-data`; without that flag only the simulated Indian data is served.

### Step 4: What to look at in the real data
1. **Overview**: average rating, negative sentiment rate, repeat purchase, on-time delivery and net revenue in R$, for the last six months of the data (up to 24 Oct 2018).
2. **Priorities**: *Late delivery* ranks first, then *Wrong item delivered*, *Damaged on arrival*, *Poor product quality* and *Support not responding*. The money column is **Revenue exposed** (see 4k for why it is not "revenue at risk").
3. **Voices**: real Portuguese reviews, filter by sentiment, theme, region (Norte, Nordeste, Centro-Oeste, Sudeste, Sul) and search text.
4. **Alerts, Themes, Segments, KPIs**: same pages, now on real data. KPIs the data cannot support (customer satisfaction score, NPS, resolution time, reopen rate, return rate) are hidden instead of shown as empty or as a false 0%.

### Step 5: Rebuild or remove the real data
```powershell
python -m voicesageai.realdata build           # rebuild (a new run is published; the dashboard picks it up by itself)
Remove-Item -Recurse -Force data_real          # remove the real dataset completely (the Dataset box disappears)
```

### Using a different real dataset later
Write a converter like `src\voicesageai\realdata\olist.py` that produces the seven raw files, then put its contract overrides in `contracts\datasets\<name>\` and a `dataset.json` in its data folder. Nothing else in the platform has to change (details in 4k).

### Troubleshooting
| Symptom | Fix |
|---|---|
| `missing Olist files ... Run: python -m voicesageai.realdata fetch` | The files are not in `data_real\olist_source\`. Run `fetch`, or copy the eight CSV files there by hand (from Kaggle: "Brazilian E-Commerce Public Dataset by Olist"). |
| `fetch` fails with a network error | Your network may block GitHub. Download the dataset from Kaggle in a browser and unzip it into `data_real\olist_source\`, then run `prepare` and `build`. |
| No Dataset box in the dashboard | `data_real\current.json` does not exist yet (run `build`), or the API was started before it existed (restart it), or you forgot `--with-real-data`, or press Ctrl+F5. |
| `pipeline: {'status': 'failed', ...}` | Read `data_real\ops.log` (last lines). The error text names the step. Run `build` again; the previous data stays published. |
| Dashboard shows the wrong currency after switching | Press Ctrl+F5. The page reloads on purpose when you switch, so all numbers are re-read. |
| Pages are empty for a department user | Department roles only see their own themes; sign in as admin or company head to see all. |

---

## 3. Phase 0: Foundation (done)

### 3.1 Goal
Fix the *what* and the *vocabulary* before writing any pipeline code: the business problem, the success
metrics, the exact shape of the incoming data, and the repo skeleton. Everything later reads from these.

### 3.2 What was produced
| Deliverable | File | Why it matters |
|---|---|---|
| Problem framing | `docs/problem_framing.md` | Analytical questions, stakeholders, success metrics with targets, risks (workbook Activity 1) |
| KPI dictionary | `docs/kpi_dictionary.md` | 13 KPIs defined once (formula, grain, source, caveats). Dashboards must read these, never re-derive |
| Source data contracts | `contracts/source_contracts.yaml` | Machine-readable schema of the 7 source tables: types, nullability, allowed values, ranges, keys |
| Generated schema doc | `docs/source_schema.md` | Human-readable rendering of the contracts (never edited by hand) |
| Repo skeleton | folders, `pyproject.toml`, `Makefile`, CI | Package layout and quality gates |

### 3.3 Design decisions
* **Contracts as the single source of truth.** The generator, the validator and the docs all read the same YAML,
  so they cannot drift apart.
* **Seven source tables**, chosen so the integrated-intelligence question can be answered: `customers`,
  `products`, `orders`, `order_items`, `deliveries`, `support_tickets`, `feedback`.
* **Ground-truth tables are declared but kept out of the product** (`planted_issues`, `feedback_labels`).

### 3.4 Done when
`pytest tests/test_contracts.py` passes (4 tests: keys exist, types valid, foreign keys resolve, reference lists exist).

---

## 4. Phase 1a: Synthetic data engine (done)

### 4.1 Goal and why it exists
There is no public dataset that has orders, deliveries, returns, tickets, revenue **and** multilingual customer
text in one place. So Phase 1a builds a **causal simulation of InsightRetail India** and then plants known
problems into it. Because the truth is known, every later phase can be *scored* (did the topic model find
the cold-chain failure? did cleaning remove the spam?) instead of judged by eye.

It is also a product asset: the same engine produces unlimited demo data for presentations and tests.

### 4.2 Key ideas (glossary)
| Term | Meaning |
|---|---|
| **Planted issue** | A deliberate problem injected into the world (for example, "East-region Fashion deliveries are late from March to June 2025"). Ten are defined in `contracts/planted_issues.yaml` |
| **Incident** | One concrete thing that went wrong on one order (late delivery, damaged item, slow refund, ...) |
| **Experience score** | A hidden number per order (0 to 1). Incidents lower it. It drives feedback, sentiment, rating and whether the customer orders again |
| **Theme** | A customer-voice topic such as `delivery_delay` or `app_crash`. 24 are defined in `contracts/theme_taxonomy.yaml` |
| **Ground truth** | Files under `data\ground_truth\` that record what really happened. Used only for evaluation |
| **Raw feed** | `data\raw\*.csv`: what the product is allowed to see, including defects |
| **Defect** | A deliberate data-quality problem (duplicate row, bad date, spam review, phone number in text, ...). Every one is logged in `injected_defects.csv` |
| **Contract check** | Validation of a table against `source_contracts.yaml`; the first data-quality gate |

### 4.3 How the simulation works
```
planted_issues.yaml + theme_taxonomy.yaml
            |
  customers (5 hidden archetypes, region, city tier, preferred language)
            |
  orders  ->  deliveries  ->  returns  ->  support tickets      each stage may raise INCIDENTS
            |
  experience score = 0.80 + customer leniency + noise - 0.9 x (1 - product of (1 - penalty_i))
            |             (+ small bonuses: early delivery, fast support)
   +--------+------------------+--------------------------+
   |                           |                          |
 feedback volume        sentiment + theme           repeat purchase
 (talkativeness,        (sigmoid of experience;     (reorder gap grows and
  worse = more)          theme = worst incident)     churn rises as experience falls)
                               |
              text in English / Hinglish / Hindi with noise
```
Main mechanics (all in `src/voicesageai/generator/simulate.py`):
* **Orders:** each customer orders repeatedly with archetype-specific gaps, seasonality (Diwali peak in
  Oct-Nov), channel, payment method, 1 to 4 items, markdowns and coupons.
* **Incidents:** each theme has a `base_rate` (normal world) and `max_rate` (worst case). Inside a planted
  issue's scope the probability slides from base towards max by the issue's *severity*.
* **Deliveries:** promised days by city tier; late-delivery probability is multiplied by a courier reliability
  factor (RapidRoute is the weakest, TrueCourier the best), so East looks slightly worse even without a planted issue.
* **Returns:** category base rate (Fashion 17%, Grocery 2%) plus increments for quality, wrong-item, damage.
* **Tickets:** probability from the incidents that occurred; resolution time depends on issue category, priority,
  slow-refund and unresponsive-support effects; CSAT is answered by about half of resolved tickets.
* **Feedback:** probability about 17% per order, higher after bad experiences; split across review, survey and social.
* **Churn:** after each order, probability of never ordering again = archetype base + 0.9 x max(0, 0.70 - experience).

### 4.4 The ten planted issues
| ID | Theme | Scope | Window | Story |
|---|---|---|---|---|
| P01 | delivery_delay | Fashion, East | Mar to Jun 2025 | Courier capacity crunch; fixed by July |
| P02 | refund_delay | all | from 15 May 2025 | Refund policy change to a 7-10 day batch |
| P03 | poor_quality | Electronics / Earphones & Speakers | Sep to mid-Dec 2024 | Defective supplier batch |
| P04 | app_crash | App channel | Aug to mid-Sep 2025 | Release 4.2 crashes at checkout |
| P05 | size_fit | Fashion / Ethnic Wear | whole period | Chronic size-chart problem |
| P06 | payment_failure | Website | Nov 2024 | Festive gateway overload |
| P07 | stale_expired | Grocery, South | Jan to Feb 2025 | Cold-chain failure |
| P08 | unresponsive_support | Central | Sep to Dec 2025 | Support vendor understaffed |
| P09 | hidden_charges | Marketplace | Jun to Aug 2024 | Shipping fee shown only at the last step |
| P10 | damaged_packaging | Home & Kitchen, West | Nov 2024 to Jan 2025 | Festive overload, fragile items |

### 4.5 What the generator writes
**`data\raw\` (the input feed; 7 tables)**

| File | One row per | Rows (default run) | Key columns |
|---|---|---|---|
| `customers.csv` | customer | 20,120 | customer_id, signup_date, city, state, region, city_tier, acquisition_channel, loyalty_tier |
| `products.csv` | SKU | 532 | product_id, sku, product_name, category, sub_category, brand, mrp, unit_cost |
| `orders.csv` | order | 82,201 | order_id, customer_id, order_ts, channel, status, payment_method, order_value, discount, shipping_fee |
| `order_items.csv` | order line | 135,465 | order_id, product_id, quantity, unit_price |
| `deliveries.csv` | shipped order | 78,320 | order_id, promised_date, delivered_date, courier, delivery_status, return_flag, refund_amount |
| `support_tickets.csv` | ticket | 8,230 | ticket_id, order_id, customer_id, created_ts, resolved_ts, issue_category, priority, status, csat_score, reopened_flag, ticket_text |
| `feedback.csv` | feedback item | 18,618 | feedback_id, source, customer_id, order_id, product_id, created_ts, rating, nps_score, feedback_text, language |

(Row counts include injected duplicates and spam; the clean counts are in `docs/data_profile.md`.)

**`data\ground_truth\` (the answer key; never read by the product)**

| File | Content | Used later to score |
|---|---|---|
| `planted_issues.csv` | the 10 issues with scope, dates, severity, story | emerging-issue detection, topic recovery |
| `feedback_labels.csv` | per feedback_id: true sentiment, primary and secondary theme, sarcasm, spam, PII flags, experience score, region, channel, language | sentiment and theme models |
| `ticket_labels.csv` | per ticket: true theme, all incidents, language, PII flag | ticket classification |
| `order_incidents.csv` | per order: incidents, experience score, delay days, returned | revenue-at-risk logic |
| `customer_truth.csv` | per customer: hidden archetype, language, talkativeness | segmentation quality (adjusted Rand index) |
| `injected_defects.csv` | per defect: table, row key, column, type, original and injected value | data-quality recall and precision |
| `manifest.json` | seed, scale, row counts, content hashes | reproducibility checks |

### 4.6 Injected data defects (18 types, 13,747 in the default run)
| Defect | Count | What it looks like | Caught by |
|---|---|---|---|
| category_format | 3,109 | `east`, ` WEST `, `app` instead of `East`, `West`, `App` | contract check |
| date_format | 2,271 | `29/03/2025 14:05` instead of ISO | contract check |
| duplicate_row | 2,229 | exact copy of a row | contract check (duplicate key) |
| range_violation | 1,528 | negative price, rating 0 or 6, NPS 11, CSAT 7 | contract check |
| missing_required | 1,166 | null city, payment method, brand, courier | contract check |
| orphan_foreign_key | 1,009 | order for customer `C999999`, item for product `P9999` | contract check |
| invalid_category | 514 | `Dispatched` order status, `Platinum` loyalty tier | contract check |
| near_duplicate | 216 | same review text, new id, seconds later | handled in Phase 1b (see 4b.5) |
| id_format | 157 | `c000123` instead of `C000123` | contract check |
| empty_text | 102 | empty feedback text | contract check |
| pii_phone / pii_email | 282 / 121 | "Call me on 98..." / "Email me at user123@example.com" inside text | handled in Phase 1b (see 4b.5) |
| spam_review | 93 | promotional link text, 5 stars | handled in Phase 1b (see 4b.5) |
| whitespace | 272 | leading/trailing/double spaces | handled in Phase 1b (see 4b.5) |
| mojibake | 176 | `â€™` instead of an apostrophe | handled in Phase 1b (see 4b.5) |
| html_entities | 180 | `&amp;`, `&#39;` | handled in Phase 1b (see 4b.5) |
| future_date | 195 | timestamp two years ahead (valid format, impossible value) | handled in Phase 1b (see 4b.5) |
| inconsistent_timestamps | 127 | ticket resolved before it was created | handled in Phase 1b (see 4b.5) |

The contract check catches **99.4%** of the structural defects. The Phase 1b-rule rows are *deliberately*
invisible to a schema check.

### 4.7 Troubleshooting
| Symptom | Cause and fix |
|---|---|
| `python` not recognised | Python not installed or not on PATH. Reinstall and tick "Add python.exe to PATH", or use `py -3.11` instead of `python` |
| *Running scripts is disabled* when activating | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again |
| `No module named voicesageai` | Virtual environment not active (prompt lacks `(.venv)`), or `pip install -e .` was skipped |
| `No module named pandas` | `pip install -r requirements-dev.txt` was skipped or run outside the venv |
| Hindi text looks like `à¤...` in Excel | Open as UTF-8 (see Step 7) or use VS Code or pandas |
| Generation feels slow or memory is tight | Use `--scale small` (3,000 customers, about 2 seconds) |
| `make` not found | Windows has no `make` by default; run the plain commands listed in section 2 |
| `DLL load failed ... An Application Control policy has blocked this file` | Windows security policy blocked a compiled file in a package. See [4.7.1](#471-fixing-an-application-control-policy-has-blocked-this-file) |
| pip cannot reach the internet | Corporate proxy: `pip install --proxy http://host:port -r requirements-dev.txt` |

#### 4.7.1 Fixing "An Application Control policy has blocked this file"
**What it means.** Windows (Smart App Control, App Control for Business / WDAC, or AppLocker) refused to load a
compiled file (`.pyd` / `.dll`) from a Python package. It is a machine security policy, not a bug in this project.
Typical sign: `numpy` loads but `pandas` is blocked (the newest builds have no reputation yet), or everything
inside a virtual environment on a non-system drive is blocked.

Try these in order; stop at the first one that makes `pytest -q` pass.

0. **Use a mature Python version (most reliable).** If `python --version` shows 3.14, install Python 3.12 next to
   it (they coexist) and rebuild the environment with it:
   ```powershell
   winget install -e --id Python.Python.3.12      # or download 3.12 from python.org
   # close and reopen PowerShell, then:
   cd D:\VoiceSageAI
   deactivate
   Remove-Item -Recurse -Force .venv
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python --version                               # must say 3.12.x
   pip install -r requirements-dev.txt
   pip install -e .
   pytest -q
   ```

1. **Use the tested pandas (`< 3`).** Newly released pandas 3.x builds are the most likely to be blocked, and this
   project is tested on pandas 2.x. `requirements.txt` now pins `pandas>=2.2,<3`.
   ```powershell
   pip uninstall -y pandas
   pip install -r requirements-dev.txt
   pytest -q
   ```
2. **Use an older, very widely installed pandas** (needs Python 3.13 or older; does not exist for 3.14):
   ```powershell
   pip install "pandas==2.2.3"
   pytest -q
   ```
3. **Reuse packages you already have working.** If `python -c "import pandas"` works *outside* the venv, rebuild the
   venv so it can see your global packages:
   ```powershell
   deactivate
   Remove-Item -Recurse -Force .venv
   python -m venv .venv --system-site-packages
   .\.venv\Scripts\Activate.ps1
   pip install pyyaml pytest ruff
   pip install -e . --no-deps
   pytest -q
   ```
   (The global pandas must be 2.2 or newer and below 3.)
4. **Run inside WSL2 (Linux on Windows).** Windows Application Control does not apply to Linux binaries.
   ```powershell
   wsl --install -d Ubuntu          # one time, then reboot if asked
   ```
   Then, in the Ubuntu terminal: `cd /mnt/d/VoiceSageAI`, create the venv *in the Linux home folder*
   (`python3 -m venv ~/venvs/vsa && source ~/venvs/vsa/bin/activate`), and follow the macOS / Linux commands in section 2.
5. **Change the policy (last resort).**
   * Managed work or university laptop: ask IT to allow the Python virtual-environment folder, or the
     publisher / file hash. Give them the blocked file name from *Event Viewer > Applications and Services Logs >
     Microsoft > Windows > CodeIntegrity > Operational*.
   * Personal Windows 11 with **Smart App Control**: *Windows Security > App & browser control > Smart App Control*.
     Turning it off cannot be undone without resetting Windows, so prefer options 1 to 4.

If none works, tell me which step failed and the Python version (`python --version`); I can also run any phase in
my own environment and hand you the generated files.

### 4.8 Measured results (default run, seed 42)
Full numbers are regenerated into `docs/data_profile.md` by `scripts\profile_synthetic_data.py`.

| Check | Result |
|---|---|
| Orders per customer / items per order | 4.08 / 1.65 |
| On-time delivery / return rate | 91.6% / 11.9% |
| Sentiment positive / neutral / negative | 55% / 23% / 22% |
| Mean rating, negative vs positive text | 2.38 vs 4.49 |
| Language mix en / Hinglish / Hindi | 59% / 28% / 13% |
| P01 East Fashion late deliveries | 33.7% in window vs 3.6% other regions |
| P02 refund ticket median resolution | 199 h after policy change vs 94 h before |
| P04 app-crash feedback per day | 1.35 in window vs 0.06 outside |
| Reorder after bad vs good experience | 59% vs 88% |
| Contract check on structural defects | 99.4% caught (12,016 of 12,085) |

### 4.9 File-by-file reference (Phase 0 and 1a)

#### Root
| File | Purpose |
|---|---|
| `README.md` | This document |
| `requirements.txt` | Runtime dependencies: pandas, numpy, pyyaml |
| `requirements-dev.txt` | Includes `requirements.txt` plus pytest and ruff |
| `pyproject.toml` | Package definition (`voicesageai`, src layout), optional extras for later phases (`warehouse`, `nlp`, `api`), pytest config (`pythonpath = src`), ruff rules (E, F, I, B; line length 120) |
| `Makefile` | Shortcuts: `generate`, `generate-clean`, `profile`, `test`, `lint`, `format`, `docs` (needs `make`) |
| `.gitignore` | Ignores `.venv`, caches, generated data files (folders kept via `.gitkeep`), egg-info |
| `.github/workflows/ci.yml` | On every push: install, `ruff check`, `pytest` |
| `_phase0.zip` | Leftover transfer archive from setup; safe to delete |

#### `contracts/` (declarative configuration; edit these, not code, to change the world)
| File | Contents |
|---|---|
| `source_contracts.yaml` | Reference value lists (categories, channels, regions, tiers, statuses, issue categories, languages) and the 7 table contracts: description, grain, primary key, foreign keys, and per-field type, nullability, allowed values, min and max. Also declares the ground-truth tables |
| `theme_taxonomy.yaml` | The 24 customer-voice themes. Per theme: label, `issue_category`, `polarity`, `stage` (when it can occur: order, return, ticket, none), `base_rate`, `max_rate`, experience `penalty`, `fixability` weight (1 to 3, used later by the priority score), and optional restrictions (`only_category`, `only_channels`) |
| `planted_issues.yaml` | Simulation start and end dates and the 10 planted issues (theme, category, sub-category, region, channel, dates, severity, story). `ALL` is a wildcard |

#### `src/voicesageai/`
| File | Purpose and main contents |
|---|---|
| `__init__.py` | Package marker |
| `contracts.py` | `load_contracts()` reads `source_contracts.yaml`; `allowed_values(field_spec, contracts)` resolves inline or referenced value lists; `column_types(table, contracts)` returns field types for a table |
| `quality/contract_check.py` | The data-quality gate. `check_table(df, table, contracts, tables)` returns one row per violation (`table, row, key, column, rule, value`). Rules: `missing_column`, `null_not_allowed`, `invalid_<type>`, `not_in_allowed_values`, `below_min`, `above_max`, `duplicate_primary_key`, `orphan_foreign_key`. Dates must be exactly `YYYY-MM-DD` or `YYYY-MM-DD HH:MM:SS`. `check_all(tables)` runs every table; `pass_rate(tables, violations)` gives the share of clean rows per table |
| `quality/__init__.py`, `ingestion/`, `nlp/`, `mining/`, `intelligence/` | Package markers; implementation arrives in later phases |

#### `src/voicesageai/generator/`
| File | Purpose and main contents |
|---|---|
| `config.py` | `GeneratorConfig(seed, scale, dirty_rate)` with scale sizes `tiny` 400, `small` 3,000, `default` 20,000, `large` 60,000 customers. `PlantedIssue` (with `matches(date, region, channel, categories, sub_categories)`). `Scenario` loads taxonomy and issues and answers `severity(...)`, `prob(theme, ...)` (incident probability in a given context) and `active_issues(date)` |
| `world.py` | Static world model: 5 regions and 41 cities with tiers, 5 fictional couriers with reliability factors, language mix per region, 5 customer **archetypes** (value seeker, premium tech, fashion loyalist, home maker, occasional browser) with category, channel and payment preferences, order gaps, churn and coupon behaviour. Builds the catalog (532 products over 25 sub-categories) and the customers. Classes `Product`, `Customer`, `Archetype`, `World`; functions `build_catalog`, `build_customers`, `build_world` |
| `lexicon.py` | All phrase banks: 252 complaint, praise and neutral **cores** (24 themes x English, Hinglish, Hindi), audio-defect extras, ticket inquiries, openers, closers, softeners, connectors, sarcasm lines, ticket openers and closers, emoji, hashtags, spam texts |
| `textgen.py` | `TextGen` composes text from the lexicon. `feedback(theme, sentiment, language, source, context, secondary, sarcastic)` and `ticket(theme, language, context, secondary)` return `(text, flags)`. Adds realistic noise: typos, casing, repeated punctuation, emoji, hashtags, and occasional phone or email (PII). `spam()` returns a promotional text |
| `simulate.py` | The engine. `Simulation(cfg).run()` returns a `Dataset(tables, truth, planted, meta)`. Internals: `_simulate_customer`, `_place_order` (order, fulfilment, incidents, returns, experience), `_maybe_ticket`, `_maybe_feedback`, `_extra_posts` (unlinked brand-level social posts), `_finalize` (sorting, id assignment, loyalty tiers, truth tables) |
| `dirty.py` | `to_raw(tables)` renders typed tables as export-style strings. `Injector(...).run()` injects the 18 defect types at the requested rate, never twice into the same cell, and returns raw tables, updated truth and the defect log |
| `cli.py` | `build(cfg)` returns clean dataset, raw (possibly dirty) tables, truth and defects. `write(cfg, out)` writes CSVs and `manifest.json`. `main()` parses `--out --seed --scale --dirty-rate` |
| `__main__.py` | Lets you run `python -m voicesageai.generator` |

#### `scripts/`
| File | Purpose |
|---|---|
| `render_schema_docs.py` | Regenerates `docs/source_schema.md` from the contracts (`make docs`) |
| `profile_synthetic_data.py` | Builds the dataset in memory and writes `docs/data_profile.md`: volumes, base rates, planted-issue recovery, defect recall |

#### `tests/`
| File | Tests |
|---|---|
| `conftest.py` | Session fixture `ds_small`: one small clean world shared by all tests |
| `test_contracts.py` (4) | Primary keys exist; field types valid; foreign keys resolve; reference lists exist |
| `test_generator.py` (13) | Clean data passes the contract with zero violations; same seed gives identical data and a different seed differs; ground truth covers every feedback and ticket; taxonomy, lexicon and scenario are consistent; Hindi text is Devanagari; **P01, P02, P04 signals are recovered**; bad experience lowers repeat purchase; sentiment and rating agree; dirty injection is logged and mostly detectable; clean mode injects nothing; the CLI writes all expected files |

#### `docs/`
| File | Contents |
|---|---|
| `problem_framing.md` | Workbook Activity 1: problem, analytical questions, stakeholders, success metrics, risks |
| `kpi_dictionary.md` | 13 KPI definitions |
| `source_schema.md` | Generated schema reference |
| `data_generation.md` | Design note for the generator and how ground truth scores later phases |
| `data_profile.md` | Generated evidence report (numbers in section 4.8 come from here) |

#### Generated and placeholder folders
| Path | Purpose |
|---|---|
| `data\raw\` | Generated input feed (7 CSVs). Git-ignored |
| `data\ground_truth\` | Generated answer key. Git-ignored |
| `data\landing\`, `data\processed\`, `data\quarantine\`, `data\warehouse.duckdb` | Phase 1b outputs (git-ignored); see 4b.6 |
| `data\staging\` | Unused so far; reserved |
| `warehouse\staging\`, `warehouse\marts\` | Phase 1b SQL (committed) |
| `api\`, `dashboard\` | Reserved for Phase 5 |

### 4.10 How to change the world
| I want to... | Do this |
|---|---|
| Plant a new issue | Add a line to `contracts/planted_issues.yaml` using an existing theme; run `pytest` then regenerate |
| Add a new theme | Add it to `theme_taxonomy.yaml`, add its cores for `en`, `hinglish`, `hi` in `lexicon.py`; `test_taxonomy_lexicon_and_scenario_are_consistent` will tell you if anything is missing |
| Make problems stronger or milder | Change `severity` in `planted_issues.yaml` or `base_rate`/`max_rate` in the taxonomy |
| Change data size or noise | `--scale` and `--dirty-rate` on the command line |
| Add a new customer type | Add an `Archetype` in `world.py` (weights must sum to 1) |

### 4.11 Known limitations
* Text is built from phrase banks, so sentiment and theme scores will be **optimistic** compared with real
  reviews. Mitigation planned in Phase 3: also benchmark sentiment on a real public review dataset and report both.
* Customer behaviour is a simplified stochastic model: associations hold *inside the simulation*; they are not
  evidence about any real retailer. Revenue-at-risk will be reported as an association, not a causal effect.
* Social posts that are not linked to an order or a customer cannot be joined to revenue (by design).

### 4.12 Definition of done for Phase 1a (all met)
- [x] Seven-table world generated reproducibly from a seed at four scales
- [x] Ten planted issues, each measurably visible (section 4.8)
- [x] Multilingual text with noise, sarcasm, mixed sentiment, PII, spam
- [x] Eighteen defect types injected and fully logged
- [x] Contract validator with row-level, explainable violations
- [x] 17 tests and lint passing; verified from a clean virtual environment
- [x] Documentation: this README, `data_generation.md`, `data_profile.md`

### 4.13 Workbook evidence this phase supports
| Workbook activity | Evidence from Phase 1a |
|---|---|
| 2 Data engineering and ingestion | Source contracts, raw feed, reproducible generation, manifest hashes |
| 3 Data quality | Defect taxonomy, `injected_defects.csv`, contract check results (section 4.6) |
| 5 Exploratory analytics | Base rates and planted patterns in `data_profile.md` |
| 12 Validation and documentation | Test suite, determinism, limitations (section 4.11) |

---

## 4b. Phase 1b: Ingestion, data quality and warehouse (done)

### 4b.1 Goal and why it exists
Phase 1a produced a feed that looks like a real operational export: wrong date formats, wrong casing, orphan
keys, duplicates, bot reviews, mojibake, phone numbers inside free text. Phase 1b is the layer that stands
between that feed and every analysis. Its promise: **everything downstream can trust the clean tables, and
nothing that was changed or rejected is ever unexplained.** It also builds the star-schema warehouse that
Phases 2 to 5 read from.

### 4b.2 Architecture
```text
data/raw/*.csv ──► LANDING ──► LOAD ──► CLEAN ──► QUALITY GATE ──► WAREHOUSE ──► SQL TESTS ──► REPORT
 (dirty feed)     immutable   all text  repair/    clean contract   dims + facts   59 checks     dq_report.md
                  run folder  no coercion null/    = 0 violations   (DuckDB or                   run_summary.json
                  + SHA-256              quarantine                 SQLite)
                                           │
                                           ├──► data/processed/run_X/clean/*.csv      (trusted tables)
                                           ├──► data/processed/run_X/audit_trail.csv  (every change)
                                           └──► data/quarantine/run_X/*.csv           (rejected rows + reason)
```
The pipeline *stops with an error* instead of publishing if row counts do not reconcile, the clean layer
violates its contract, a warehouse test fails, or personal data survives in text.

### 4b.3 Design principles
1. **Nothing disappears silently.** For every table, `input rows = clean rows + quarantined rows`. This is
   asserted in code on every run (`CleanResult.reconciliation`) and again in the tests.
2. **Repair only what a rule can recover with certainty.** Case, padding, date format, text encoding, a flipped
   sign on a price: repaired. A rating of 6: set to NULL (never invented). A quantity of 0 or an order for a customer who does
   not exist: the row is quarantined.
3. **Every change is auditable.** One row per change in `audit_trail.csv` (table, row key, column, rule, action,
   before, after). Free-text columns never store before/after values, because they may contain personal data.
4. **A row can break several rules; all are recorded.** A row with a future date *and* an unknown customer gets
   two audit events and one quarantine record whose `dq_detail` lists both. The first rule raised is the
   `dq_rule`.
5. **Rules are data, not code, where possible.** Thresholds, aliases, spam vocabulary, which columns may be
   NULL after cleaning: `contracts/dq_policy.yaml`. The *clean layer's* contract is the source contract plus the
   documented relaxations in that file (e.g. `"Unknown"` is allowed for an imputed courier).
6. **Reproducible.** Same input gives byte-identical clean CSVs and audit trail (tested).

### 4b.4 Ingestion
* **Landing (`ingestion/landing.py`).** Copies the 7 contract tables from the raw folder into
  `data/landing/run_<id>/`, writes `_manifest.json` (rows, bytes, SHA-256 per file, UTC time, source path),
  verifies each copy by hash, and refuses to overwrite an existing run. `verify()` re-hashes a landed run and
  raises if any file was modified afterwards. A missing source file aborts the landing and removes the partial
  run folder. Row counts use a real CSV parser, so a review containing a line break counts as one record.
* **Loader (`ingestion/loader.py`).** Reads every column **as text** and turns empty fields into `None`. No
  automatic type guessing, so `"007"` stays `"007"`, and a malformed date arrives intact to be judged by the rules
  instead of being silently turned into `NaT`. It checks that every contract column is present.

### 4b.5 The cleaning rules
Each rule has a name that appears in the audit trail, the quarantine file and the report. "Defect" = the
Phase 1a defect type it answers.

| Rule (audit name) | What it detects | Action | Why this action |
|---|---|---|---|
| `duplicate_row` | Whole row identical to an earlier row | Quarantine the copy | Run **first**, so copies never generate repair noise |
| `duplicate_primary_key` | Same key, different content | Quarantine later row | Cannot know which version is right; keep first, flag the rest |
| `category_format` | `east`, `EAST`, `" East "`, `"Website "` | Repair to the canonical value | Case/padding is not information |
| `invalid_category` | Value not in the allowed list, e.g. loyalty `Platinum`, order status `Dispatched`, language `english`/`Hindi`/`EN` | Language: map via aliases. Loyalty: NULL (column is nullable). Order status: **infer** from the delivery record (returned, in transit, delivered; no delivery means Cancelled) | Infer only when another table proves it; otherwise NULL |
| `date_format` | `dd/mm/yyyy` and `dd/mm/yyyy hh:mm` in ISO columns | Parse and rewrite as ISO | Unambiguous because the source is day-first only |
| `future_date` | Event timestamp after the policy cut-off (`as_of`, which is the run date by default, + 1 day tolerance) | Quarantine | A date two years ahead cannot be repaired by rule |
| `invalid_date` | Text that is not a real calendar date (e.g. `2026-02-29`) | Quarantine | Same outcome as a future date |
| `inconsistent_timestamps` | Ticket resolved before it was created | Swap back | The two values are both present and exactly exchanged |
| `range_violation` | Negative price/value (`mrp`, `unit_cost`, `order_value`, `discount`, `shipping_fee`, `unit_price`) | Repair with `abs()` | Sign error on a money field |
| | Rating 0 or 6, NPS −1 or 11, CSAT 0 or 7, negative refund | Set to NULL | True value unknowable |
| | Quantity 0 or −1 | Quarantine line | A line with no quantity has no meaning (configurable in the policy) |
| `missing_required` | NULL in a required column (`city`, `brand`, `payment_method`, `courier`) | Fill with `"Unknown"` and log it | Keeps the row, makes the gap visible and countable |
| `id_format` | `c004323` instead of `C004323` | Upper-case and trim | Keys are case-insensitive in the business |
| `orphan_foreign_key` | Key pointing at nothing (order for unknown customer, line for unknown product) | Required link: quarantine the row. Optional link (feedback/ticket order, product, customer): NULL the link and keep the row | Feedback is still valuable without its order id |
| `cascade_parent_quarantined` | Child of a row that was quarantined (order line, delivery, ticket/feedback link) | Quarantine or NULL, same as above | Labelled differently from a true orphan, so you can see *why* it was lost |
| `whitespace` | Leading/trailing/double spaces in names and text | Collapse and trim | |
| `html_entities` | `&amp;`, `&#39;` | Unescape | |
| `mojibake` | `â€™`, `â€“` (UTF-8 read as Windows-1252) | Reverse sequence by sequence | Works inside Devanagari text, where whole-string decoding fails |
| (silent standard step) | Curly quotes/dashes, non-breaking space | Normalise to ASCII | One form for tokenisers and lexicons later; not audited |
| `empty_text` | Feedback with no text | Quarantine | Nothing to analyse |
| `spam_review` | Promotional or bot text (score below) | Quarantine | Not customer voice |
| `near_duplicate` | Same customer/order/product and same normalised text within 300 s of an earlier one (text at least 15 chars) | Quarantine the later one | Double-submits and replays |
| `pii_phone`, `pii_email` | Indian mobile numbers (with or without +91), e-mail addresses in text | **Mask** to `[PHONE]` / `[EMAIL]` | Row is kept; personal data is not |

**Spam score** (`quality/text.py`, weights in the policy): URL or domain +2.0, each promo phrase +1.0 (max 2),
heavy word repetition +1.5, anonymous 5-star +0.5, shouting +0.5; quarantine at ≥ 2.0. An anonymous post alone is
never spam (about 1,700 genuine anonymous social posts exist in the feed).

### 4b.6 What the output files look like
* `clean/<table>.csv`: typed, canonical, contract-conformant. Dates are ISO text, money is numeric, flags are booleans.
* `audit_trail.csv`: `table,row_key,column,rule,action,before,after`. Actions: `repaired`, `nulled`, `masked`, `quarantined`.
* `quarantine/<table>.csv`: original source columns + `row_key`, `dq_rule` (primary reason), `dq_detail` (all reasons).
* `run_summary.json`: counts, pass rates, test results, recall; `dq_report.md`: the human version.

### 4b.7 Scoring the cleaning against the answer key
`quality/evaluate.py` compares what the engine did with `injected_defects.csv` (13,747 logged defects).
Definitions: **effective defect** = an injected defect that really changed the data; **recall** = share with a
matching audit event on the same row; **repair accuracy** = share of repairs equal to the original value;
**false positive** = an engine action (cascades excluded) on a row that has no injected defect of any kind.

Three honest adjustments (all in the code, all documented there):
1. The injector logs some **no-ops** (it "adds" `&amp;` to a review that contains no `&`): 418 entries
   (mostly HTML-entity and mojibake injections on texts without `&` or `'`) change nothing, so they are
   excluded. For the same reason, 15 PII entries are excluded because another defect had blanked the text.
2. If a later defect **re-keyed** a row (an order line with a bad quantity whose product id was then overwritten),
   the logged key no longer exists in the feed. 4 entries are excluded; those rows *were* caught under their new key.
3. A near-duplicate of a row whose text was blanked is rejected as `empty_text`, and an unreadable calendar date
   such as `2026-02-29` is rejected as `invalid_date`: the outcome is the same, so they count as detections.

**Results, default run (seed 42):**

| Measure | Result |
|---|---|
| Effective injected defects | 13,310 |
| Recall (all 17 defect types) | **100.00%** (≥ 99.97% before adjustment 2) |
| Repair accuracy (category, date, id, whitespace, HTML, mojibake) | **100%** of 5,717 checked repairs equal the original |
| False-positive rows | **0** |
| Personal data left in clean text | **0** (118 e-mails and 273 phones masked) |
| Tickets resolved before created after cleaning | 0 |
| Contract pass rate raw → clean | 93.1%–98.4% → **100%** on every table |
| Clean feed (no injected defects) | **0 rows quarantined** (tested): the rules do not hurt good data |

**Read this result with care.** The defects were injected by us, with patterns we also know. 100% proves the
rules are correct and complete *for these patterns*; it does not promise 100% on a real feed whose mess has other
shapes. That is why the pipeline also reports the rate of rejections per rule on every run (see "drift" in the
limitations) and why the rules live in a policy file that a data steward can extend.

### 4b.8 The warehouse (star schema)
Built from the clean layer on **DuckDB** (SQLite fallback), rebuilt from scratch every run.
```text
                      dim_date ─┐          ┌─ dim_channel
                  dim_customer ─┤          ├─ dim_region
                    dim_product ┼─ fact_order_items     fact_orders ─┬─ dim_customer
                                │                                   ├─ dim_channel, dim_region, dim_courier, dim_date
        dim_source, dim_language ┤
        dim_customer, dim_product├─ fact_feedback       fact_tickets ─┬─ dim_customer, dim_region, dim_date
        dim_channel, dim_region ─┘                       dim_theme (24 themes; linked to feedback in Phase 3)
```
| Table | Grain | Notes |
|---|---|---|
| `fact_orders` | order | Delivery attributes folded in (0..1 per order): promised/delivered date keys, `days_late`, `is_on_time`, `return_flag`, `refund_amount`; `net_revenue` = order_value − discount unless Cancelled/Returned (KPI 11) |
| `fact_order_items` | order line | `line_amount = quantity × unit_price` |
| `fact_tickets` | ticket | `resolution_hours`, `reopened_flag`, `csat_score` (KPIs 2, 7, 8) |
| `fact_feedback` | feedback item | Clean, de-duplicated, PII-masked text; rating, NPS, channel and region taken from the linked order/customer |
| `dim_customer`, `dim_product`, `dim_courier` | entity | Integer surrogate keys; **key −1 = Unknown/anonymous**, so facts never hold NULL foreign keys and joins stay inner |
| `dim_date` | day | yyyymmdd key, year, quarter, month, week start (Monday), weekday, weekend flag |
| `dim_channel`, `dim_region`, `dim_source`, `dim_language` | small | From the contract reference values |
| `dim_theme` | theme | From `theme_taxonomy.yaml`; facts reference it from Phase 3 |
| `v_feedback_enriched` | view | Feedback with every dimension attribute attached, for analysts who do not want joins |

Column-level listing, generated from the real tables: `docs/warehouse_schema.md`.

**Design decisions.** (1) Layers are `clean_*` (loaded as-is) → `stg_*` (keys, light derivation) → `dim_*`/`fact_*`,
in numbered SQL files run in order. (2) Dates are stored as ISO text plus an integer `date_key`, and durations
(`days_late`, `resolution_hours`) are computed once in Python, so the SQL contains no engine-specific date
functions and runs unchanged on DuckDB and SQLite. (3) Constraints are verified by tests rather than declared,
because `CREATE TABLE AS` is the fastest portable path and the tests are stricter than constraints.

**The 59 SQL data tests** (`warehouse/tests.py`; each is a query that must return 0): unique and non-null key for
every fact/dimension; every fact foreign key resolves (18 relationships); fact row counts equal the clean row
counts; rating 1–5, NPS 0–10, CSAT 1–5, resolution hours ≥ 0, net revenue ≥ 0, quantity ≥ 1; cancelled/returned
orders carry no net revenue; on-time flag only when delivered; no e-mail address in any text; revenue totals
reconcile with staging; the enriched view keeps every feedback row.

### 4b.9 Files created in this phase
```text
contracts/dq_policy.yaml                        policy: cut-off date, Unknown-fill columns, nullable repairs, aliases,
                                                near-duplicate window, spam vocabulary and weights, PII masks,
                                                sign-flip columns, range-violation actions
src/voicesageai/ingestion/{landing,loader}.py   immutable landing zone; lossless text loader
src/voicesageai/quality/{text,policy,cleaner,evaluate,report}.py
src/voicesageai/warehouse/{engine,build,tests}.py
src/voicesageai/pipeline.py                     the one-command orchestrator and CLI
warehouse/staging/*.sql   warehouse/marts/*.sql the star schema as plain SQL
scripts/query_warehouse.py  scripts/render_warehouse_docs.py
tests/test_text.py test_ingestion.py test_cleaner.py test_pipeline.py
docs/warehouse_schema.md  docs/data_quality_report.md
```

#### File-by-file reference
| File | What it does |
|---|---|
| `contracts/dq_policy.yaml` | All tunable quality policy (see above). Change a threshold or alias here, not in code. |
| `ingestion/landing.py` | `land(raw_dir, landing_root, run_id)` copy + hash + manifest, atomic and immutable; `verify(run_dir)` tamper check; `sha256_file`, `count_data_rows`. |
| `ingestion/loader.py` | `load_run(run_dir)` returns the 7 tables as text with `None` for blanks, restricted to contract columns; `load_table(path)`. |
| `quality/text.py` | Pure functions, no pandas: `fix_mojibake` (per sequence), `unescape_html`, `normalize_whitespace`, `normalize_typography`, `clean_text`, `mask_pii`, `has_pii`, `normalize_for_match`, `repetition_ratio`, `spam_score`. |
| `quality/policy.py` | `load_policy()`; `clean_contract()` = source contract + the policy's documented relaxations. |
| `quality/cleaner.py` | `Cleaner(raw).run()` → `CleanResult(tables, quarantine, audit, input_rows)`. Per-table methods in dependency order (customers, products, deliveries, orders, order lines, delivery FK, tickets, feedback). Internals: `_flag` records violations, `_flush` moves flagged rows to quarantine once per table, `_set`/`_ev` apply and audit changes. Accepts in-memory frames as well as landed CSVs. |
| `quality/evaluate.py` | `evaluate(result, raw, defects, contracts)` → per-defect recall and repair accuracy, false positives, PII leaks, timestamp post-condition. Answer key is used only here. |
| `quality/report.py` | Renders the Markdown report. |
| `warehouse/engine.py` | `Warehouse(path, engine)`: one interface over DuckDB and SQLite (`load`, `execute`, `run_sql_files`, `query`, `scalar`); `duckdb_available()`. |
| `warehouse/build.py` | `build(clean, path, engine)`: derive durations, build `dim_date` and reference dimensions, run staging then mart SQL. |
| `warehouse/tests.py` | `run_tests(wh, clean)` → DataFrame of the 59 tests with violation counts. |
| `pipeline.py` | `run(...)` and the CLI. Steps: land, verify, load, clean, contract gate, write outputs, score (optional), warehouse, tests, report; strict mode raises on any failed gate. |
| `warehouse/staging/10..30_*.sql` | `stg_orders`, `stg_deliveries`, `stg_tickets`, `stg_feedback`. |
| `warehouse/marts/10..40_*.sql` | Dimensions, facts, and `v_feedback_enriched`. |
| `scripts/query_warehouse.py` | Five example business questions against the warehouse. |
| `scripts/render_warehouse_docs.py` | Regenerates `docs/warehouse_schema.md` from real tables. |
| `tests/test_text.py` | Mojibake next to Devanagari, healthy text untouched, HTML/whitespace, PII masking and its non-matches (order ids, prices, @handles), spam separation. |
| `tests/test_ingestion.py` | Hashing and quoted-newline row counts, immutability, tamper detection, no partial run on a missing file, text-only loading. |
| `tests/test_cleaner.py` | Hand-built rows: two defects on one row both audited, cascades labelled, exact repairs, timestamp swap, NULL-not-invent, Unknown fill, status inference, feedback text/PII/spam/empty/near-duplicate, exact duplicates first. |
| `tests/test_pipeline.py` | End to end on generated data: reconciliation, clean contract, recall/false positives/PII, per-defect recall and repair accuracy, warehouse tests, determinism (byte-identical), clean feed untouched, DuckDB and SQLite parity. |

### 4b.10 Known limitations
* **Answer-key realism.** See 4b.7: 100% is on defect patterns we also authored. Real feeds need rules
  extended by someone who knows the source systems; the policy file and the audit trail are built for that.
* **Cut-off date.** `as_of` is `today` by default (the run date); a fixed date can be set for a replay.
* **Status inference** uses the delivery record. It was right for all 324 repaired orders in the seed-42 run, but
  where a real `Cancelled` order has a stray delivery row it would be inferred as delivered.
* **Near-duplicate detection** is exact on normalised text. Paraphrased double posts are not caught (a fuzzy match
  can be added when real data shows the need).
* **Spam** is lexical. A subtle fake review with no link, promo phrase or repetition passes. Phase 3 can add a
  model-based check.
* **PII** covers Indian mobile numbers and e-mail addresses. Names, addresses and ID numbers in free text are not
  masked yet.
* **Drift monitoring** is limited to the per-run rejection counts in the report; thresholded alerts come in Phase 6.
* **Full rebuild** every run (no incremental loads). Fine at this scale; incremental landing is a Phase 6 item.

### 4b.11 Definition of done (all met)
- [x] Recall ≥ 95% for every defect type → measured 100% (17 of 17 types).
- [x] Zero silent drops: `input = clean + quarantined` for every table, asserted in code and tests.
- [x] Star-schema tests pass: 59 of 59, on DuckDB and SQLite.
- [x] Clean layer has zero violations of the clean contract.
- [x] No personal data in clean text; masked counts reported.
- [x] A clean feed passes through untouched (no false positives); the pipeline is byte-for-byte reproducible.
- [x] One command from raw files to warehouse and report; README run guide verified.
- [x] 44 automated tests pass; lint clean.

### 4b.12 Workbook evidence this phase supports
* Data understanding and quality assessment: `docs/data_quality_report.md` (pass rate before/after, defects by type).
* Data cleaning and preparation: `contracts/dq_policy.yaml`, `quality/cleaner.py`, the audit trail, the quarantine files.
* Data modelling / warehousing: `warehouse/*.sql`, `docs/warehouse_schema.md`, the star-schema diagram above,
  the 59 data tests, `scripts/query_warehouse.py` output.
* Governance and privacy: PII masking rules, immutable landing with checksums, quarantine with reasons.

---

## 4c. Phase 2: KPI layer, segmentation and issue scan (done)

### 4c.1 Goal and why it exists
Phase 1b made the data trustworthy. Phase 2 makes it *answerable*: every business metric is defined once and
computed once, customers are grouped into segments a manager can act on, and a label-free scan looks for the months
when something went wrong. Everything later (NLP, revenue-at-risk, the API, the dashboard) reads these tables
instead of re-deriving numbers.

### 4c.2 The KPI semantic layer
`contracts/kpi_definitions.yaml` is the single definition of each KPI: the base tables, the filter, the numerator
and denominator expressions, the scale, the direction that counts as good, and the dimensions it can be sliced by.
`warehouse/kpi.py` compiles it into one SQL statement and creates **`kpi_monthly`**:

| Column | Meaning |
|---|---|
| `kpi_id`, `kpi` | Number and name from `docs/kpi_dictionary.md` |
| `year_month` | Calendar month of the order / ticket / feedback |
| `dimension`, `member` | e.g. `region` / `East`; `overall` / `All` for the total |
| `numerator`, `denominator`, `n` | The ingredients, so any aggregate can be re-weighted correctly (sum numerators and denominators, never average percentages) |
| `suppressed`, `value` | `suppressed = 1` and `value` NULL when `n < 30` (the dictionary's minimum-cell-size rule); otherwise `scale * numerator / denominator` |

Nine of the 13 dictionary KPIs are live: 1 Avg Rating, 2 CSAT, 3 NPS proxy, 6 Repeat Purchase 90d, 7 Avg Resolution
Time, 8 Reopen Rate, 9 On-Time Delivery, 10 Return Rate, 11 Net Revenue. KPIs 4, 5, 12 and 13 need NLP output and
arrive in Phases 3 and 4 (they are listed under `deferred`). `dim_kpi` holds labels, units and good direction.
KPI 6 is implemented at order grain (each delivered order counts once if the customer orders again within 90 days;
the last 90 days of data are excluded because the window is not fully observed), and the dictionary says so.
**Whole-dataset values:** on-time 91.6%, return rate 12.0%, average rating 4.0, CSAT 58.2%, NPS proxy 14.8,
repeat purchase 65.2%, resolution time 65.8 h, reopen rate 7.2%.

**Trust:** 11 SQL tests recompute the headline KPIs directly from the facts and require equality (to 1e-9
relative), check that region slices add up to the overall count, that suppressed cells carry no value, and that
percentages stay in range.

### 4c.3 Customer segmentation (`mining/segmentation.py`)
Per customer (18,605 who placed a non-cancelled order) the engine computes orders, net revenue, basket size,
recency, discount share, return rate, late-delivery rate, tickets and category mix, then produces two views:

* **RFM segments** (business language). Recency, frequency and monetary value are scored 1 to 5 by rank (rank-based
  so the many one-order customers still split evenly). Rules: *Champions* R,F,M all ≥ 4; *Loyal* F ≥ 4 and R ≥ 3;
  *Potential loyalists* R ≥ 4 and F ≥ 2; *New customers* R = 5 and F = 1; *At risk* R ≤ 2 and F ≥ 3;
  *Hibernating* R ≤ 2; otherwise *Needs attention*. Seed-42 result: Champions are 16% of customers and **35.5% of
  revenue**; *At risk* customers hold **22.4% of revenue**, the largest recoverable pool.
* **Behavioural clusters** (data-driven). k-means (written in numpy, k-means++ seeding, 8 restarts, fixed seed) on
  standardised order frequency, basket size, discount share, return rate and category mix, k = 5. Clusters are
  named after the feature they stand out on: Tech buyers (AOV 4,459, 40% of revenue), Home makers, Fashion shoppers
  (return rate 20.9% against about 10% elsewhere), Beauty buyers, Grocery stockers. An elbow table is reported; k = 5
  is a choice, not a finding.

**How good are the clusters?** The simulation hid five customer archetypes, so we can check. Share of each
archetype found in its single best cluster: premium tech **75%**, fashion loyalist **75%**, home maker **63%**,
value seeker 37%, occasional browser 31%. Adjusted Rand index 0.17. Reading: archetypes defined by *what they buy*
are recovered well; archetypes defined by *how they shop* (deal-hunting, rarely ordering) overlap with the others in
these features, so behaviour alone does not separate them. That is a real limit of the method, not a bug, and the
RFM view covers the frequency/recency dimension those clusters miss.

### 4c.4 Issue scan (`mining/eda.py`)
For every KPI series (KPI x dimension x member, 24 months) the scan computes a robust z-score of each month against
the series' own median and median absolute deviation, and keeps runs of **at least two consecutive months** that are
at least 3 robust standard deviations worse than normal in the KPI's bad direction. No labels are used.

**Result against the ten planted issues (seed 42):** 14 episodes found; 4 of the 9 issues that have a
single-dimension signature were recovered, each in the correct window:

| Planted issue | Found as |
|---|---|
| P01 East delivery delay (Mar to Jun 2025) | On-time delivery in East, 2025-03 to 2025-06, z = 4.7: **exactly the planted window** |
| P02 refund delay (from 15 May 2025) | Overall resolution time, 2025-06 to 2025-12, 42 h baseline rising to 116 h, z = 12.8 |
| P07 Grocery cold-chain failure (Jan to Feb 2025) | Grocery average rating, 2025-02 to 2025-03 |
| P08 Central support understaffing (Sep to Dec 2025) | Central resolution time, 2025-09 to 2025-10, peak 240 h |

Not found by KPI trends: **P03** poor audio quality, **P04** app crash, **P06** payment failure (one month), **P09**
hidden charges, **P10** damaged packaging, and the chronic **P05**. They affect a few percent of orders, so the
monthly *average* rating barely moves. This is the central finding of the phase: **operational timing metrics expose
operational problems; experience-quality problems hide in the text.** Finding them is exactly what Phase 3 (themes
from the words customers write) is for.

Honest notes: all 14 episodes overlap a planted issue, but "explained" is judged leniently (a slow-refund policy
legitimately lengthens resolution time in every channel and region, so those slices count), and the lenient list was
written by us who know the answer. On real data some episodes will be unexplained, and the report lists them as
candidates for investigation. Single-month blips are ignored by design.

### 4c.5 Files created in this phase
```text
contracts/kpi_definitions.yaml                  the KPI semantic layer: 9 KPI definitions + min cell size
src/voicesageai/warehouse/kpi.py                compiles the YAML into SQL; builds kpi_monthly and dim_kpi
src/voicesageai/mining/segmentation.py          features, RFM, k-means, labelling, scoring vs archetypes
src/voicesageai/mining/eda.py                   robust change-point scan; scoring vs planted issues
src/voicesageai/mining/phase2.py                orchestration + report rendering
tests/test_phase2.py                            10 tests
docs/eda_report.md                              committed example output (seed 42)
```
Changed: `warehouse/staging/10_stg_orders.sql` and `marts/20_fact_orders.sql` (repeat-purchase columns),
`warehouse/build.py` (computes them), `warehouse/tests.py` (+11 KPI/segment tests), `pipeline.py` (Phase 2 step),
`quality/report.py` (number formatting), `scripts/query_warehouse.py` (+3 queries), `docs/kpi_dictionary.md`.

#### File-by-file reference
| File | What it does |
|---|---|
| `contracts/kpi_definitions.yaml` | One entry per KPI (`from`, `where`, `num`, `den`, `scale`, `dims`, `good`). Add a dimension or KPI here; no Python changes. |
| `warehouse/kpi.py` | `load_kpis()`, `kpi_sql()` (pure function, unit-tested), `build_kpis(wh)`. |
| `mining/segmentation.py` | `customer_features(wh)` (one SQL query), `rfm(df)`, `kmeans(x, k, seed)`, `elbow`, `segment`, `adjusted_rand`, `score_clusters` (answer key used only here), `summarise`, `build_segments(wh)` (writes `customer_segments`). |
| `mining/eda.py` | `scan(kpi, meta, z_cut=3, min_months=2)`; `score_recovery`, `false_alarm_rate` (answer key used only here); `EXPECTED` and `KNOCK_ON` map planted issues to the series they should disturb. |
| `mining/phase2.py` | `run(wh, truth_dir)` builds KPIs, segments and episodes and returns all results; `render(res)` writes the report. |
| `tests/test_phase2.py` | KPI definitions complete (all 13 accounted for) and compile with the suppression rule; k-means deterministic and exact on separable blobs; adjusted Rand 1 for identical and about 0 for random labels; RFM quintiles balanced despite ties and rules respected; the scan finds a planted dip, ignores noise, ignores improvements and suppressed cells; end to end on the full default dataset: all 70 warehouse tests, East on-time episode exactly 2025-03 to 2025-06, at least 4 issues recovered, archetype recovery thresholds. |

### 4c.6 Known limitations
* The scan sees only what the KPI series show. Five of ten planted issues need text; combinations such as
  "Grocery in the South" are diluted in single-dimension series. Phase 3 and 4 address this.
* Robust z-scores assume a mostly normal history. An issue that lasts more than half the history would become the
  baseline (P05 is chronic and is, by design, not a time-series finding; it shows up in the by-category tables:
  Fashion has the lowest rating).
* k = 5 is fixed, not selected; clusters from different datasets are not comparable by label.
* Repeat purchase is at order grain, not customer grain.
* NPS and CSAT have small monthly cells in some slices; suppressed below 30 observations.

### 4c.7 Definition of done (all met)
- [x] Nine KPIs defined once, computed once, tested against direct computation; the other four explicitly deferred.
- [x] Minimum-cell-size rule enforced inside the layer.
- [x] RFM and behavioural segments for every ordering customer, with revenue and risk profile per segment.
- [x] Segments scored against the hidden archetypes (honest result: strong for category-driven ones).
- [x] Issue scan finds the planted East delivery problem in exactly the right window, plus three more.
- [x] 54 automated tests pass; lint clean; one command still runs everything.

### 4c.8 Workbook evidence this phase supports
* Exploratory data analysis: `docs/eda_report.md` (KPIs by dimension and trend, segment profiles).
* KPI definition and measurement: `contracts/kpi_definitions.yaml`, `docs/kpi_dictionary.md`, the `kpi_monthly` table.
* Customer segmentation: RFM rules, k-means method, validation against known archetypes.
* Insight: the finding that operational issues are visible in KPIs while quality issues need text analysis.

---

## 4d. Phase 3: NLP engine (done)

### 4d.1 Goal and why it exists
Phase 2 showed that monthly averages barely move for quality-type problems (only 4 of 9 planted issues were visible).
The signal lives in what customers *say*. Phase 3 turns 17,884 free-text reviews in three language registers into
structured data: a sentiment, a theme and a confidence per row, loaded into the warehouse so that every later phase
(revenue at risk, priorities, alerts) can count themes the way it already counts orders.

### 4d.2 Architecture
```
clean feedback text --normalize--> features --> sentiment model --+
                                       |                           +--> fact_feedback_nlp --> theme_monthly (KPI 5)
annotations.csv (4,000 labelled rows) -+--> theme model ----------+                     \--> kpi_monthly (KPI 4)
negative text --> NMF topics (no labels) --> compared with the answer key (evaluation only)
```

### 4d.3 Design principles
* **Training sees only annotations.** The answer key is read after training, only to score the result.
* **Keep what carries sentiment.** Negations, intensifiers, emoji and `!!` are features; there is no stop-word removal.
* **A baseline always runs alongside.** The lexicon scorer shows what the learned model adds (0.81 to 0.996 held-out; 0.40 to 0.85 on new wording).
* **Report the honest number.** The synthetic generator is templated, so held-out scores are inflated. A separate
  60-item challenge set, written by hand in all three registers, estimates generalisation.
* **Graceful degradation.** No annotations or no scikit-learn: the pipeline skips Phase 3 and everything else works.

### 4d.4 How it works
1. **Preprocessing** (`nlp/preprocess.py`). Unicode normalisation, removal of URLs, handles and masked placeholders,
   hashtag to word, emoji to `emo_pos`/`emo_neg`/`emo_neu` tokens, `!!` to an `emph` token, repeated characters
   collapsed (`sooo` to `soo`), Hinglish spelling variants unified (`nhi`, `nahin` to `nahi`).
2. **Language detection**. Devanagari share at least 0.3 means Hindi; Hinglish marker words mean Hinglish; else English (98.3% accurate on the corpus).
3. **Sentiment**. TF-IDF on words (1-2 grams) and characters (2-5 grams; robust to spelling variation) plus three
   lexicon features, logistic regression with balanced class weights, C=1. A larger C fit the templates tighter and
   generalised worse on the challenge set (0.80 versus 0.85 to 0.87).
4. **Themes**. The same features without the lexicon, 24 classes; the second most likely theme is stored when its probability is at least 0.25.
5. **Topic discovery** (`nlp/topics.py`). NMF on negative text, no labels. A planted theme counts as recovered when
   some topic is at least half that theme. Short templated text fragments each theme over many topics, so recovery
   rises with topic count: 4/10 at 20, 5/10 at 40, 6/10 at 60, **10/10 at 100**.
6. **Warehouse**. `fact_feedback_nlp` (one row per feedback), `theme_monthly` (month x slice x theme share, cells under 30 rows suppressed), and KPI 4 negative sentiment rate compiled into `kpi_monthly` (the KPI file now supports `requires:` for KPIs that need an NLP table).

### 4d.5 Results (default run, seed 42)
| Test | Result | Target |
|---|---|---|
| Held-out sentiment macro-F1 | 0.996 (lexicon 0.807) | at least 0.80 |
| Held-out theme accuracy | 0.967 (top-2 coverage 0.998) | n/a |
| Independent challenge sentiment accuracy | 0.85 (lexicon 0.40) | honest estimate |
| Challenge theme accuracy | 0.77 | honest estimate |
| Planted themes recovered by topics | 10/10 at 100 topics | at least 85% |
| Warehouse data tests | 78/78 | all |

Planted issues in the predicted themes (share of reviews inside the issue's slice and window versus the same slice outside):
refund delay 7.0% vs 0.8% (P02), app crash 6.9% vs 0.5% (P04), hidden charges 7.0% vs 0.2% (P09), poor quality in
earphones 23% vs 1.6% (P03), stale goods in South grocery 26% vs 1.7% (P07). Every non-chronic planted issue is visible; this is
the evidence that text analysis finds what the KPI scan missed.

### 4d.6 Files created in this phase
| File | What it is |
|---|---|
| `src/voicesageai/nlp/preprocess.py` | `normalize`, `tokens`, `detect_language`; Hinglish variant map and marker words. |
| `src/voicesageai/nlp/lexicon_sentiment.py` | Rule baseline in three registers with a negation window; also supplies three features to the sentiment model. |
| `src/voicesageai/nlp/annotate.py` | Builds the simulated annotation sample (stratified, 4% label noise, excludes injected rows). Has a command line. |
| `src/voicesageai/nlp/models.py` | `TextClassifier` (TF-IDF word + character features, logistic regression), top-feature inspection, training fingerprint. |
| `src/voicesageai/nlp/topics.py` | NMF topic discovery, planted-theme recovery scoring, recovery-by-topic-count curve. |
| `src/voicesageai/nlp/evaluate.py` | Held-out metrics (by language, sarcasm, unseen wording, confidence), challenge-set scoring, language accuracy, planted-issue visibility. |
| `src/voicesageai/nlp/run.py` | Orchestration: train, score all rows, load tables, save model, evaluate, render `nlp_report.md`. |
| `warehouse/nlp_theme_monthly.sql` | Builds `theme_monthly` (KPI 5). |
| `contracts/nlp_challenge_set.csv` | 60 hand-written reviews (20 each English, Hinglish, Hindi) with sentiment and, where unambiguous, theme labels. |
| `contracts/kpi_definitions.yaml` (changed) | Adds KPI 4; `requires:` support; KPI 5 listed as delivered by `theme_monthly`; deferred is now 12 and 13. |
| `src/voicesageai/warehouse/{kpi,tests}.py` (changed) | KPIs with unmet `requires` are skipped; `nlp_tests` adds 8 data tests. |
| `src/voicesageai/pipeline.py` (changed) | Step 7 runs the NLP engine; `--annotations` option; new summary fields. |
| `tests/test_nlp.py` | 11 tests: preprocessing, language, lexicon, annotation sampling, graceful skip, targets, determinism. |
| `docs/model_card.md` | Intended use, method, data, measured performance, limitations. |

### 4d.7 Known limitations
* Training and held-out text come from the same template generator; the held-out score overstates real-world accuracy (use the challenge set).
* The challenge set has only 60 items; per-language differences are not statistically firm.
* Sarcasm is not handled (macro-F1 0.33 on 61 sarcastic reviews).
* Annotation is simulated; real use needs real annotators and an inter-annotator agreement check.
* Topic discovery needs about 100 topics on this text; it suggests candidates, it does not replace the classifier.
* The "real public review benchmark" exit criterion in the roadmap is not met: no external dataset is reachable from the build environment. Add one when connected.

### 4d.8 Definition of done (all met except the external benchmark)
Sentiment macro-F1 at least 0.80, planted-theme recovery at least 85%, all data tests pass, graceful skip without scikit-learn, model card written, README updated.

### 4d.9 Workbook evidence this phase supports
Activities 7 (text preprocessing), 8 (sentiment), 9 (topics and themes).

---

## 4e. Phase 4: Integrated customer intelligence (done)

### 4e.1 Goal and why it exists
Phases 1 to 3 produced clean data, KPIs and a theme for every review. A manager still cannot answer the four questions that decide action: *What is costing us money? Which problem do we fix first? What just started going wrong? What exactly should we do, and who owns it?* Phase 4 answers each with a number, an interval or a test, and a quote from a real customer.

### 4e.2 Architecture
```
fact_feedback + fact_feedback_nlp + fact_orders + customer_segments
                         |  intelligence/join.py (one analysis frame)
        +----------------+-----------------+------------------------+
        v                v                 v                        v
  risk.py          priority.py       emerging.py             recommend.py
  retention gap    score + rank      weekly + 4-week         owner, action, evidence,
  and INR at risk                    Poisson surge test      hotspot, verbatims
        +----------------+-----------------+------------------------+
                         v
   tables: revenue_at_risk, revenue_at_risk_segment, priority_scores, emerging_alerts, recommendations
```

### 4e.3 Design principles
* **Measured, not assumed.** Revenue at risk uses what customers did next (repeat purchase within 90 days), not a guessed churn rate.
* **Every estimate carries uncertainty.** Bootstrap 95% intervals; a theme with too few cases gets no estimate rather than a shaky one.
* **Alerts are statistics, not thresholds.** Surges are judged against a theme's own recent baseline with an exact Poisson tail probability.
* **Scored against the answer key.** Detection, lag and false alarms are measured against the planted issues; the risk model is checked against the generator's true penalties.
* **Rules live in contracts.** The action playbook is `contracts/actions.yaml`; fixability comes from the taxonomy.

### 4e.4 How each part works
1. **Join** (`join.py`). One row per feedback: text, theme, sentiment, confidence, region, channel, category, loyalty tier, RFM segment, and, when the feedback is about an order, that order's value and its 90-day repeat outcome.
2. **Retention gap** (`risk.py`). Treated = orders whose feedback was assigned theme T; reference = orders whose feedback was not negative. Only orders old enough to know the 90-day outcome are used. The gap is the reference repeat rate minus the treated rate, directly standardised over region x channel x loyalty tier so the groups are compared like for like. Bootstrap (300 draws) gives the interval.
3. **Revenue at risk.** Orders per month with theme T (last six months) x 12 x gap x average order value. Reported with a low and high from the gap interval and split by RFM segment.
4. **Priority score** (`priority.py`). revenue at risk x negative rate x fixability/3, scaled to 100. Prevalence enters through revenue at risk (volume), so it is not multiplied in twice. Momentum compares the last 90 days with the 90 before.
5. **Emerging issues** (`emerging.py`). For each of 17 complaint themes in each slice (overall, 3 single dimensions, 3 pairs: 731 theme-slice series), the expected count comes from the previous 12 weeks' rate (shrunk toward the long-run rate for thin slices); the observed count is tested with the Poisson tail on a single week and on a trailing four-week window. Two scales are needed because a regional slice has only one or two events a week even during a real problem. An alert fires on two hot weeks in a row, on one extreme week, or on a hot four-week window.
6. **Recommendations** (`recommend.py`). The top ten themes by priority get an owner, action and success metric from the playbook, evidence (revenue at risk, retention gap, prevalence, momentum), a hotspot slice (largest over-representation in the last 90 days), any urgent alert (recent, at least 8 events), and up to three recent negative verbatims chosen to cover different languages.

### 4e.5 Results (default run, seed 42)
| Test | Result |
|---|---|
| Non-chronic planted issues that raised an alert | **9 of 9** |
| Median lag from the true start to the alert | **16 days** (3 days for the refund policy change, 36 for the East Fashion delay) |
| Alerts raised / matching no planted issue | 93 / 16 (0.011 per theme-slice-year) |
| Chronic issue P05 (size charts) | not an onset by design; it is ranked high by the priority score instead |
| Measured retention gap vs generator's true penalty, Spearman | 0.62 (17 themes) |
| Total annual revenue at risk (run-rate) | INR 1,343,358 |
| Top priorities | Slow refund (100), Late delivery (41), Size or fit (30), Poor quality (27), Damaged on arrival (21) |
| Warehouse data tests | 87/87 |

The Phase 2 KPI scan found 4 of 9 planted issues; the text-based alerts find 9 of 9. That difference is the business case for the NLP layer.

### 4e.6 Files created in this phase
| File | What it is |
|---|---|
| `src/voicesageai/intelligence/join.py` | Builds the analysis frame (feedback + NLP + customer + order outcome + segment). |
| `src/voicesageai/intelligence/risk.py` | `retention_gap` (standardised, bootstrap) and `revenue_at_risk` (by theme and by RFM segment). |
| `src/voicesageai/intelligence/priority.py` | Priority score, rank, prevalence and momentum. |
| `src/voicesageai/intelligence/emerging.py` | Poisson surge scan over slices at two time scales; `score_alerts` matches alerts to planted issues (evaluation only). |
| `src/voicesageai/intelligence/recommend.py` | Playbook lookup, hotspot finder, verbatim selector, ranked recommendation table. |
| `src/voicesageai/intelligence/run.py` | Orchestration, table loading, validation against the answer key, markdown report. |
| `contracts/actions.yaml` | Owner, action and success metric for each of 17 complaint themes. |
| `src/voicesageai/warehouse/engine.py` (changed) | Adds `Warehouse.open_existing` (open a built warehouse without rebuilding it). |
| `src/voicesageai/warehouse/tests.py` (changed) | Adds `intelligence_tests` (9 tests). |
| `src/voicesageai/pipeline.py` (changed) | Step 9 runs Phase 4, writes five CSVs and the report, prints a `phase 4:` line. |
| `tests/test_intelligence.py` | 9 tests: Poisson tail correct, surge detected and quiet series silent, scope rule, retention gap recovers a planted difference, playbook complete, and end-to-end targets. |
| `docs/intelligence_report.md` | Example report for seed 42. |

### 4e.7 Known limitations
* **Association, not causation.** The retention gap is standardised over three variables; unmeasured differences between customers remain. It is validated against the generator's true penalties (Spearman 0.62), which a real dataset cannot offer.
* **Lower bound.** Only customers who write feedback about an order are counted; silent churners are not.
* **Dependence on the NLP layer.** A theme assigned wrongly changes both the gap and the alerts. Held-out accuracy is high on synthetic text; on real text expect more noise.
* **False alarms are mostly small-count blips** (four events where 0.2 were expected) in thin slices; the urgent flag therefore needs at least 8 events.
* **Fine-grained issues alert late.** The damaged-packaging issue in West Home & Kitchen alerted after 72 days, the lowest-volume case.
* Pair slices (region x channel and so on) can attribute an issue to a narrow slice (for example Central + App for the Central support problem) when a wider one would be a better description.
* Alert thresholds were tuned on this dataset (seed 42); the tests give headroom, but a different dataset needs its own check.

### 4e.8 Definition of done (all met)
Every non-chronic planted issue alerted with a measured lag and false-alarm rate; recommendations link to verbatims and numbers; all 87 data tests pass; README updated.

### 4e.9 Workbook evidence this phase supports
Activities 10 (revenue-at-risk and priority) and 11 (emerging-issue detection and recommendations).

---

## 4f. Phase 5: API and dashboard (done)

### 4f.1 Goal and why it exists
Phases 1 to 4 produce answers in files and tables. Managers need them in a place they can open, filter and trust. Phase 5 adds a typed HTTP API and a dashboard so that one number means one thing everywhere: the dashboard never computes a metric, it only shows what the semantic layer and the intelligence tables contain.

### 4f.2 Architecture
```
warehouse (DuckDB or SQLite file, opened read-only)
        |  api/db.py  (parameterised SQL, identifiers whitelisted)
        v
FastAPI app (api/app.py, api/schemas.py)  --  /api/v1/...  JSON + CSV export
        |
        +-- serves dashboard/dist at "/"   (React + Recharts, built once)
```

### 4f.3 Design principles
* **Read-only.** The warehouse is opened read-only and only GET routes exist; any write verb returns 405.
* **One source of truth.** KPIs come from `kpi_monthly`, themes from `theme_monthly`, risk and recommendations from the Phase 4 tables. A test proves the headline average rating equals a direct computation from the feedback facts.
* **Honest empties.** Cells with fewer than 30 observations are returned as `null` and drawn as gaps. A KPI that matures late (the 90-day repeat rate) is shown for its latest available month, with that month named.
* **Safe by construction.** Every value is a bound parameter; dimension names, tables and CSV exports come from whitelists. The search box is length-limited. Tests try SQL injection through three routes.
* **Accessible.** Status is never colour alone (arrow plus word), tables and buttons are keyboard operable, light and dark themes follow the system, and the layout works from 360 px up.
* **Works without Node.** `dashboard/dist` is committed, so the Python API alone serves the whole product.

### 4f.4 The API (all under `/api/v1`; analytical endpoints are GET; sign-in, issue status, user admin and refresh are POST/PATCH)
| Endpoint | Returns |
|---|---|
| `/health` | status, engine, version, missing tables, data-through month |
| `/dimensions` | members of each filter (regions, channels, categories, languages, sources, themes, months) |
| `/summary` | headline KPIs (latest value, change, trend), sentiment mix, revenue at risk, urgent items |
| `/kpis`, `/kpis/{kpi}`, `/kpis/{kpi}/members` | KPI metadata; a monthly series for any dimension and member |
| `/themes`, `/themes/{theme}/trend` | theme share over the last N months with momentum; monthly trend per slice |
| `/priorities`, `/risk`, `/risk/segments` | priority ranking; revenue at risk with intervals; at risk by RFM segment |
| `/alerts` | surge alerts (filter by theme, date, minimum events) |
| `/recommendations` | ranked actions with owner, evidence and verbatims |
| `/segments` | RFM segments and behavioural clusters |
| `/feedback` | searchable, filterable, paginated review text (limit at most 100) |
| `/export/{table}.csv` | CSV of one of seven whitelisted tables |
| `/data/status` | which run is being served, when it was published, the newest date, and the state of any refresh (any signed-in user) |
| `POST /admin/refresh` | start a refresh to now (admin scope; answers 202, or 409 if one is already running) |

### 4f.5 The dashboard
| Tab | What it answers |
|---|---|
| Overview | How are we doing this month? Ten KPIs with trend and change, revenue at risk, sentiment mix, what needs attention now. |
| KPIs | Any KPI over time, broken down by region, channel, category, source, language or courier. |
| Themes | What are customers talking about, and is it growing? Click a theme for its trend in any slice. |
| Priorities | Which problem first, and what does each cost (with 95% intervals)? |
| Alerts | What is surging right now? |
| Actions | What to do, who owns it, the evidence, and what customers said. |
| Segments | Which customers are most valuable and most exposed? |
| Voices | Read the actual reviews, filtered by sentiment, theme, region, channel, language or free text. |

### 4f.6 Verification performed
* 12 automated API tests (run against the SQLite engine, so both engines are covered by the suite) including KPI equality with direct computation, injection attempts, pagination and limits, PII absence in served text, read-only behaviour, whitelisted export and clear failure when the warehouse is missing.
* The built dashboard was opened in a real browser at 1280 px and 390 px widths on the full dataset: all eight tabs render, no console errors, no horizontal scrolling.

### 4f.7 Files created in this phase
| File | What it is |
|---|---|
| `src/voicesageai/api/__init__.py` | Exports `create_app`. |
| `src/voicesageai/api/app.py` | The application factory: all routes, whitelists, static dashboard mount, CORS for the dev server. |
| `src/voicesageai/api/db.py` | Read-only DuckDB/SQLite access with bound parameters and clean JSON values (NaN to null). |
| `src/voicesageai/api/schemas.py` | Pydantic response models (the API contract). |
| `src/voicesageai/api/__main__.py` | `python -m voicesageai.api` launcher (`--db`, `--host`, `--port`). |
| `src/voicesageai/warehouse/engine.py` (changed in Phase 4) | `Warehouse.open_existing`, used by scripts that read a built warehouse. |
| `dashboard/package.json`, `package-lock.json`, `vite.config.js`, `index.html` | Build setup (React 18, Recharts 2, Vite 5) with a dev proxy to the API. |
| `dashboard/src/main.jsx`, `App.jsx` | Entry point; the tab shell with a health banner. |
| `dashboard/src/api.js`, `format.js` | Fetch client with a loading/error hook; number, rupee and month formatting. |
| `dashboard/src/components.jsx`, `styles.css` | Shared pieces (cards, tables, sparkline, selectors) and the light/dark theme. |
| `dashboard/src/pages/*.jsx` | One file per tab: Overview, Kpis, Themes, Priorities, Alerts, Actions, Segments, Voices. |
| `dashboard/dist/` | The built dashboard that the API serves (committed). |
| `tests/test_api.py` | 12 API tests. |
| `Makefile` (changed) | `make serve`, `make dashboard`. |
| `requirements.txt`, `requirements-dev.txt`, `pyproject.toml`, `.github/workflows/ci.yml` (changed) | fastapi, uvicorn, httpx; CI installs the extras. |

### 4f.8 Known limitations
* (Resolved in Phase 6: user name + password sign-in, roles and an audit log; see 4g.)
* One warehouse, loaded at start-up: after a new pipeline run, restart the API.
* The dashboard shows the latest pipeline run, not live data; scheduling was added in Phase 6 (see 4g).
* The review text is synthetic and already masked, but a real deployment must re-check masking before exposing text.
* The JavaScript bundle is about 550 KB (160 KB compressed); fine locally, worth code-splitting before a public deployment.
* The dashboard has no automated browser tests; it was checked by hand in a browser at two widths.

### 4f.9 Definition of done (all met)
Each KPI shown equals the semantic-layer value (tested), the application works on laptop and phone widths, all tests pass, and the README is updated.

---

## 4g. Phase 6: Hardening (done)

### 4g.1 Goal and why it exists
Phases 1 to 5 produce correct numbers once. Phase 6 makes them dependable every day: runs that retry and cannot corrupt what is being served, checks that say when data or the model has gone off, access control, packaging, and honest documentation of what the system cannot do.

### 4g.2 Architecture
```text
raw feed -> scheduler (lock, retries, own run folder)
              -> pipeline (clean, contract gate, warehouse, KPIs, NLP, intelligence)
              -> monitoring (freshness, volume, quality, drift, model) -> history.jsonl
              -> gate: ALERT = keep the run but do not publish   |  otherwise atomic update of current.json
API (password login, roles, rate limit, audit) --reads--> current.json -> newest warehouse (reopened automatically)
```

### 4g.3 Design principles
* **A failed or bad run never reaches users.** Every attempt writes into its own folder; only a successful, non-ALERT run is published, by atomically replacing one small pointer file.
* **Monitoring compares against the past, not a fantasy.** Drift is measured with the Population Stability Index (PSI) of the last 90 days against earlier data.
* **Least privilege.** Three roles with four scopes (people sign in with user name + password; API keys remain for scripts); review text and exports need explicit scopes; everything sensitive is logged.
* **Secrets are never stored.** Passwords are kept only as salted scrypt hashes, sessions as hashes in memory.
* **Honesty over polish.** `docs/limitations.md` lists what is unproven.

### 4g.4 Monitoring checks (thresholds in `contracts/monitoring.yaml`)
| Group | Checks | WARN / ALERT |
|---|---|---|
| Freshness | newest record per source vs the newest source; optional wall-clock age | lag over 14 days |
| Volume | rows vs previous run; last full week of feedback vs 12-week median | 30% / 50%; weekly 40% |
| Quality | quarantine rate per table, and change since last run | 5% / 10%; +2 points |
| Input drift | PSI of language mix and sentiment mix; theme mix (INFO only, since a real shift is the point) | 0.10 / 0.25 |
| Model behaviour | challenge-set accuracy, low-confidence share, unseen-word share, text length ratio | accuracy under 0.75; +5 pts; +3 pts; 1.5x |
| Tests | warehouse data tests | any failure |

### 4g.5 Access control
| Role | Scopes | Can use |
|---|---|---|
| viewer | metrics | KPIs, themes, priorities, alerts, actions, segments |
| analyst | metrics, text, export | + review text, verbatims, CSV downloads |
| admin | all + admin | + Health, runs, monitoring, audit |
401 for no or an expired session (or a wrong password at login), 403 for a missing scope, 429 over the rate limit. Text, export and admin calls and every 401/403/429 are written to `data/audit.log` (sign-in attempts included, never passwords). Responses carry security headers and `Cache-Control: no-store`.

### 4g.6 Results
| Check | Result |
|---|---|
| Scheduled run on the default dataset | published, monitoring OK, 87/87 data tests |
| Challenge-set accuracy in monitoring | 0.85 (floor 0.75) |
| Tests | 108 passed (86 earlier + 22 new in `tests/test_ops.py`) |
| Browser check with user name + password | login and wrong-password message work; admin sees 9 tabs, viewer 7; no console errors |
| Demo (`ops.demo`, small scale) | runs end to end and publishes |
| Docker | written, not built |

A bug found by the demo and fixed in this phase: `nlp.evaluate.confidence_buckets` crashed on some data sizes (pandas column clash). It is rewritten and covered by a regression test.

### 4g.7 Files created or changed in this phase
| File | What it is |
|---|---|
| `contracts/monitoring.yaml` | All monitoring thresholds. |
| `contracts/access.yaml` | Roles, scopes and the rate limit. |
| `src/voicesageai/ops/monitor.py` | `psi`, the five check groups, `assess` (appends to `monitoring/history.jsonl`), `render`. |
| `src/voicesageai/ops/scheduler.py` | Guarded run: lock, retries with backoff, gate, atomic publish of `current.json`, pruning, `ops.log`, optional webhook. |
| `src/voicesageai/ops/users.py` | Dashboard users: create, list, set-password, disable/enable; scrypt password hashes; password and user-name rules. |
| `src/voicesageai/ops/keys.py` | API keys for scripts (hash only). |
| `src/voicesageai/ops/demo.py` | One-command demo. |
| `src/voicesageai/api/auth.py` | Key ring, rate limiter, access middleware, audit log, security headers. |
| `src/voicesageai/api/db.py` (changed) | Accepts a warehouse file or the `current.json` pointer and reopens when it changes. |
| `src/voicesageai/api/app.py`, `schemas.py`, `__main__.py` (changed) | `/me`, `/admin/*`, scoped text, richer `/health`, launcher safety. |
| `src/voicesageai/pipeline.py`, `nlp/run.py` (changed) | Monitoring step, `--monitor-history`, vocabulary returned for drift. |
| `src/voicesageai/nlp/evaluate.py` (changed) | Robust `confidence_buckets`. |
| `dashboard/src/auth.jsx`, `api.js`, `pages/Health.jsx`, `App.jsx` (changed) | User name + password login screen, session token handling, scope-aware tabs, Health page, authenticated downloads. |
| `Dockerfile`, `docker-compose.yml`, `.dockerignore` | Container packaging (untested). |
| `Makefile` (changed) | `schedule`, `demo`, `users`, `serve`, `dashboard`, `annotate`. |
| `tests/test_ops.py` | 22 tests: PSI, each monitoring group, keys, password hashing, login, sessions, lockout, scheduler retries/gate/lock, RBAC, audit, rate limit, pointer swap, launcher refusal, regression. |
| `docs/runbook.md` | Daily operation, failures, key rotation, scheduling, backup, Docker, security. |
| `docs/limitations.md` | Final limitations. |
| `docs/findings.md` | Result vs target for every phase. |
| `docs/method_card_intelligence.md` | Method card for Phase 4. |
| `docs/monitoring_report.md` | Example monitoring report. |
| `docs/model_card.md` (changed) | Adds production monitoring. |

### 4g.8 Known limitations
See `docs/limitations.md`. The main ones: synthetic data and thresholds tuned on seed 42; no real public benchmark; Docker untested; no TLS, single sign-on or key expiry; single machine; no automated browser tests.

### 4g.9 Definition of done (all met except where noted)
Guarded scheduled run with retries and publish gate (met); freshness and drift monitoring (met); role-based access with audit (met); Docker packaging (written, **untested**); model cards, runbook, limitations (met); all 108 tests pass (met).

### 4g.10 Workbook evidence this phase supports
Activity 12 (deployment, monitoring and governance) and the final findings table: use `docs/findings.md` as the source of every number.

---

## 4h. Enhancement round: ranges, departments, issue tracker, new UI (done)

### What changed and why
| Request | What was built |
|---|---|
| Date ranges on all pages | Every analytical endpoint accepts `from` and `to` (YYYY-MM-DD). With no range the stored pipeline tables are returned. With a range the numbers are recomputed live (`api/live.py`): volumes come from the window, the retention gap from all history, so revenue at risk = orders per month x 12 x gap x AOV scaled to the window length. Results are cached per run and window. Monthly tables (themes, KPIs) include any month touching the window. |
| Roles | `contracts/access.yaml` v2 defines viewer ("User"), analyst, admin, dept_user and dept_head, each with scopes (company, metrics, text, export, resolve, users, admin). |
| Departments | `contracts/actions.yaml` maps the 17 complaint themes to 7 departments. Department roles are filtered on the server for every endpoint; they cannot reach company-wide KPIs or segments. |
| Issue tracker | `api/issues.py` keeps status (pending, in_process, resolved), the resolver, time and note in `issues.db` (SQLite, next to `current.json`) plus an append-only history. It survives pipeline runs. |
| User administration | `/admin/users` (list, create, edit) with last-admin and self-lockout protection. |
| UI | Gradient and glass design, light/dark theme, fluid full-width layout, interactive login. |

### Files added or changed
| File | Purpose |
|---|---|
| `contracts/access.yaml` | Roles, labels, scopes, which roles are department-scoped. |
| `contracts/actions.yaml` | Each theme's department, owner, action and success metric. |
| `src/voicesageai/org.py` | Reads the two contracts: roles, scopes, departments, themes of a department. |
| `src/voicesageai/ops/users.py` | Create, update, disable users; CLI with `--department` and `--full-name`; `list` shows departments. |
| `src/voicesageai/ops/keys.py` | API keys for scripts; department roles are refused. |
| `src/voicesageai/api/auth.py` | Sessions rebuilt from the live user record on each request (a role change or disable is immediate), scope checks, audit, login lockout. |
| `src/voicesageai/api/issues.py` | Issue status store and history. |
| `src/voicesageai/api/live.py` | Date-range engine with caching. |
| `src/voicesageai/api/app.py` | All endpoints (v1.2.0): ranges, department filters, `/issues`, `/issues/history`, `POST /issues/{theme}/status`, `/admin/users`. |
| `src/voicesageai/api/schemas.py` | Summary and Dimensions gain window, department and issue counts. |
| `dashboard/src/styles.css` | Theme variables, glass, layout, responsive rules. |
| `dashboard/src/state.jsx` | Theme, toasts, date-range state and presets. |
| `dashboard/src/api.js`, `components.jsx`, `charts.jsx`, `icons.jsx`, `format.js` | Data hook with range parameters, shared UI parts. |
| `dashboard/src/auth.jsx`, `RangeBar.jsx`, `App.jsx`, `main.jsx` | Login, range bar, sidebar shell, routing. |
| `dashboard/src/pages/*.jsx` | Overview, Kpis, Themes, Priorities, Alerts, Segments, Voices, Issues, Users, Health (the old Actions page is now Issues). |
| `tests/test_ops.py` | Three new tests: department scoping and resolution record, date ranges, user administration. |

### Roles at a glance
| Role | Sees | Can change |
|---|---|---|
| User (viewer) | Company KPIs, segments, metrics | nothing |
| Analyst | + customer text and CSV export | nothing |
| Admin | everything, issue status and who resolved it, audit and health | users |
| Department User | own department's metrics and text | nothing |
| Department Head | own department's metrics and text | status of own department's issues |

### Design decisions
- Departments are derived from complaint themes, so scoping needs no new data.
- Admins observe resolution but do not change it, so the record shows who actually did the work.
- Presets count back from the newest data, so the demo works whenever you run it.

---

## 4i. Multilingual voices and a feed that runs to now (done)

### What changed and why
| Request | What was built |
|---|---|
| Native voices in Hindi, Bengali, Marathi, Telugu, Tamil, Gujarati, Urdu, Kannada, Odia, Malayalam and more | Phrase packs for ten languages in their own scripts (Bengali, Marathi, Telugu, Tamil, Gujarati, Urdu, Kannada, Odia, Malayalam and Punjabi) next to the existing English, Hinglish and Hindi. Each pack covers all 24 themes (3 phrasings each) plus openers, closers, connectors, ticket wording and inquiry text. |
| Who writes in which language | Each customer's language follows the state: Tamil Nadu is Tamil, West Bengal Bengali, Maharashtra Marathi, Gujarat Gujarati, Karnataka Kannada, Kerala Malayalam, Odisha Odia, Telangana and Andhra Pradesh Telugu, Punjab Punjabi, and Hindi elsewhere. English and Hinglish stay common, a small share of Hindi-belt customers and of Hyderabad, Lucknow and Delhi write Urdu. |
| The text must be understood | The NLP now keeps vowel signs and joiners of every script, splits sentences on the danda and the Urdu full stop, detects the language from the Unicode script (Hindi vs Marathi by function words), and reads sentiment from stems in each language. The classifier already used character n-grams, so it needed no change; the annotation sample now has a per-language floor so small languages are learned. |
| Voices up to the current date and time | The simulator can end at any moment (`--end today`). Nothing is created after "now", five new issues are planted in 2026, the cut-off for future dates is the run date, and `ops.refresh` regenerates the feed through now and runs the scheduled pipeline. |

### Files added or changed
| File | Purpose |
|---|---|
| `src/voicesageai/generator/packs/__init__.py` | Registry of language packs and their scripts. |
| `src/voicesageai/generator/packs/{bn,mr,te,ta,gu,ur,kn,or_,ml,pa}.py` | One phrase pack per language (`or_` because `or` is a Python keyword). |
| `src/voicesageai/generator/lexicon.py` | Merges the packs into the phrase banks. |
| `src/voicesageai/generator/world.py` | `STATE_LANG`, `URDU_SHARE`, `LANGUAGES`, `pick_language`. |
| `src/voicesageai/generator/{config,simulate,cli}.py` | `end_date` and `as_of`, no future records, `--end`, planted issues that start after the end are left out. |
| `src/voicesageai/generator/dirty.py` | Injected future dates always land after the real current year. |
| `contracts/planted_issues.yaml` | Issues P11 to P15 (2026). |
| `contracts/source_contracts.yaml`, `contracts/dq_policy.yaml` | 13 languages, name aliases (Bengali, Odia, Urdu ...), `as_of: today`. |
| `contracts/nlp_challenge_set.csv` | 60 more hand-written reviews (6 per new language) the generator never produced. |
| `src/voicesageai/nlp/preprocess.py` | All-script normalisation and language detection. |
| `src/voicesageai/nlp/lexicon_indic.py`, `lexicon_sentiment.py` | Sentiment stems and negators for ten languages (prefix matching, because the languages attach suffixes). |
| `src/voicesageai/nlp/annotate.py` | Per-language floor in the annotation sample. |
| `src/voicesageai/quality/cleaner.py` | `as_of: today` support. |
| `src/voicesageai/ops/refresh.py` | One command: feed to now, annotations, scheduled run. |
| `dashboard/src/format.js`, `pages/Voices.jsx`, `styles.css` | Language names, right-to-left text, fonts for every script. |
| `tests/test_multilingual.py` | 13 tests: packs, scripts, detection, normalisation, cleaning, sentiment baseline, language by state, dates up to now. |

### Measured on the default feed through 29 Oct 2026 (seed 42)
* Held-out sentiment macro-F1 0.988 and theme accuracy 0.946; language detection 0.986.
* On 120 hand-written reviews in 13 languages the model gets 0.883 sentiment accuracy and 0.70 theme accuracy. The new languages have only 6 hand-written reviews each, so read those per-language numbers as indications, not measurements.
* All five 2026 issues are alerted by the text-based detector (13 of 14 non-chronic issues overall, median lag 16 days); the two issues active today were flagged on 11 October.
* Quarantine rates 0.6 to 3.9 percent per table; all 87 warehouse tests pass.

### Design decisions
* Phrases are written natively, not machine-translated word for word, and every pack has the same structure so a language can be added by copying one file.
* Native-language posts are code-mixed on purpose: brand names, handles and hashtags stay in Latin script, as on real social media.
* The learned model is language-agnostic (character n-grams); the per-language parts are only the lexicon baseline, the detector and the sample.

---

## 4j. Refresh button, scheduled refresh and a faster dashboard (done)

### What changed and why
| Request | What was built |
|---|---|
| A refresh button to update the data up to the current date and time | `POST /api/v1/admin/refresh` (admin only) starts `python -m voicesageai.ops.refresh` in a **separate process**, so a long run never slows the API and a crash cannot take the dashboard down. `GET /api/v1/data/status` reports the step and time. The dashboard shows a **Data through** stamp for everyone and a **Refresh data** button with a progress window for admins. One refresh at a time; the action is written to the audit log. When the run publishes, the API follows the new data without a restart, caches are emptied, and every page reloads. |
| Run it regularly (accepted from the previous answer) | `scripts\refresh_data.bat` and `scripts\schedule_refresh.ps1` register a daily Windows scheduled task (section 2j, step 4). |
| Charts and data loading are too slow | See "Why it was slow" below. Measured in a browser, the page repaints at 57 frames per second instead of 5 when idle, switching pages takes about half the time, and going back to a page is instant. |

### Why it was slow (measured, not guessed)
The API itself was fast: every endpoint answered in under 0.6 s cold and under 0.15 s warm. The delay was in the browser:
* Three screen-sized blobs behind the page were blurred with `filter: blur(70px)` and **moved continuously**, and every card applied `backdrop-filter: blur(20px)` over them. The browser therefore recomputed the blur of dozens of cards on every frame, even when nothing was happening, and charts and page changes had to compete with it.
* Opening the dashboard fetched `/health`, then `/me`, then `/dimensions`, one after the other, before any page started loading; going back to a page fetched everything again; nothing was compressed; the first request after a start loaded the whole feedback table (about half a second).

| Measured in headless Chromium, CPU slowed 4 times, same data | Before | After |
|---|---|---|
| Frames per second while idle | 4.7 | 57 |
| Average time to show a page (8 pages) | 0.80 s | 0.45 s |
| Changing the period (second page of data) | 1.12 s | 0.48 s |
| Going back to a page you already opened | full reload | instant (cached for two minutes) |

These are measurements of the browser behaviour on this project's data in a test browser, not of your PC; on a computer with a fast graphics card the original problem would have been milder.

### What was done about it
* **Background**: the blobs are now plain radial gradients that do not move (no blur filter). Cards use the same translucent fill without live blur; the real blur is kept on the few bars that sit over scrolling content (menu, top bar, period bar, dialogs). The look is the same on the soft background; only the per-frame cost is gone.
* **Requests**: `/health`, the user and the filter lists are asked for at the same time; identical requests share one answer; answers are cached for two minutes and emptied after any change (issue status, user change, refresh, sign-in/out); page code for the other tabs is fetched while the first page is drawn.
* **Charts and loading states**: chart animation shortened from 0.9 s to 0.35 s, count-ups from 0.7 s to 0.45 s, and the loading skeleton fades instead of sliding a gradient.
* **Server**: responses are gzip-compressed; hashed dashboard files are cached for a year and `index.html` is always revalidated; the filter lists, KPI list and headline numbers are computed once per published run; the data frame is loaded in the background when the server starts and after each refresh.

### Two date-dependent bugs found by running a real refresh, and fixed
Running the button against the real pipeline on a new date exposed bugs that the fixed test date had hidden. Either would have made the scheduled daily refresh fail on some days.
* **Missing values treated as text** (`generator/dirty.py`, `quality/cleaner.py`): pandas stores a missing cell as NaN, which counts as true. The defect injector then "damaged" empty ticket text (a crash) and swapped timestamps on tickets that had no resolution time (leaving a ticket with no creation time), and the spam check called a text method on NaN. All three now use an explicit "is a real value" test. A defect that changes nothing is no longer logged as a defect.
* **A blank required time was not set aside** (`quality/cleaner.py`): a required date or time that is blank is now quarantined (`missing_required_date`) instead of passing through and failing the quality gate for the whole run.
* **Silent failure when the warehouse SQL folder is missing** (`warehouse/engine.py`): it now raises a clear error instead of building a warehouse without its fact tables.
A sweep over 20 end dates (leap years included) and four new regression tests cover these.

### Files added or changed
| File | Purpose |
|---|---|
| `src/voicesageai/api/refresh_job.py` | Runs the refresh as a child process, tracks steps and elapsed time, allows one at a time, kills a run after 45 minutes, warms the caches when done. |
| `src/voicesageai/api/app.py` | `/data/status`, `POST /admin/refresh`, gzip, cache headers for dashboard files, per-run memo of dimensions, KPI list and headlines, background warm-up (version 1.3.0). |
| `src/voicesageai/api/__main__.py` | Starts the server with the warm-up on. |
| `src/voicesageai/ops/refresh.py` | Prints `::step` progress lines for the dashboard. |
| `src/voicesageai/generator/dirty.py`, `quality/cleaner.py`, `warehouse/engine.py` | The fixes above. |
| `dashboard/src/refresh.jsx` | Data stamp, Refresh data button and progress window. |
| `dashboard/src/api.js`, `state.jsx`, `App.jsx` | Request cache and sharing, data-version reload, parallel start, page-code prefetch. |
| `dashboard/src/components.jsx` | Dialogs are drawn at the page root (a blurred header would otherwise trap them). |
| `dashboard/src/styles.css`, `charts.jsx`, `pages/*.jsx` | Cheaper background and cards, shorter animations. |
| `scripts/refresh_data.bat`, `scripts/schedule_refresh.ps1` | Daily scheduled refresh for Windows. |
| `tests/test_ops.py` | 5 tests: admin-only and one-at-a-time refresh, audit entry, failed and busy refresh, status, compression and cache headers. |
| `tests/test_generator.py`, `tests/test_cleaner.py` | 4 regression tests for the date-dependent bugs. |

### Verified
* Browser run of the real thing: sign in, **Refresh data**, progress window, completion message, stamp and period bar move from 29 Oct to 30 Oct, in light and dark mode. The pipeline run took about two minutes in the test environment.
* 144 automated tests pass (ruff clean). The dashboard itself has no automated tests.

### Known limitations
* "Refresh" regenerates the simulated feed through now (see 4i). With a real source it would load the new rows; the button, status and schedule stay the same.
* The scheduled task runs only while you are signed in to Windows (the default for a task created without a password).
* A refresh takes a few minutes and uses a lot of CPU while it runs; the dashboard keeps answering but can be a little slower meanwhile.
* The two-minute client cache means a change made by another person (for example an issue status) appears within two minutes, or at once after a reload.

---

## 4k. Real data: the Olist dataset next to the simulated data (done)

### What changed and why
| Request | What was built |
|---|---|
| "I don't have real data. Find a big real dataset and use it, together with the system-generated data" | The public **Olist** dataset (a Brazilian marketplace) is converted into the seven tables the pipeline already understands and runs through the **same** landing, cleaning, warehouse, NLP, KPI, intelligence and monitoring steps. It sits next to the simulated data; the dashboard has a **Dataset** switch. |
| Keep the two honest | The datasets are stored in separate folders (`data\` and `data_real\`), with separate warehouses, issue trackers and caches. A request names its dataset (`X-Dataset` header); no page ever combines them. Users, roles and the audit log are shared. |

Why Olist: it is real customer text with real star ratings, big (99,441 orders, 96,096 customers, 102,425 order lines, 43,465 written reviews), relational (reviews link to orders, orders to customers, items and products), public, and reachable from a script. Indian datasets with real multilingual reviews exist but were not reachable from the build environment; Olist is Brazilian and in Portuguese, so it proves the platform on real data but is not Indian retail.

### How Olist becomes the seven tables (`realdata/olist.py`)
| Platform table | Built from | Notes |
|---|---|---|
| `customers` (96,096) | customers file | One row per **real person** (`customer_unique_id`; Olist's `customer_id` changes per order). Region from the state code (Norte, Nordeste, Centro-Oeste, Sudeste, Sul). City tier from how many customers a city has (top 10 = Tier 1, 150 or more = Tier 2). Sign-up date = first order. |
| `products` (32,951) | products + category translation | The 70+ Olist categories are grouped into 12 (Electronics, Home & Furniture, Appliances, Health & Beauty, Fashion, ...). **No cost data exists, so `unit_cost` is empty** (never invented). Brand = the main seller. |
| `orders` (99,441) | orders + items + payments | Status mapped (delivered, cancelled, in transit); payment method = the largest payment (Credit Card, Boleto, Debit Card, Voucher). Order value = sum of item prices. |
| `order_items` (102,425) | order items | One row per order and product (repeat lines are summed). |
| `deliveries` (99,441) | order dates | Promised date, delivered date, status (Delivered, Delayed, Failed, In Transit). Courier is the constant "Seller-shipped" because Olist has no carrier field. |
| `support_tickets` (0) | none | Olist has no tickets. The table stays **empty**; nothing is invented. |
| `feedback` (43,465 in, 43,265 kept) | reviews | **Only reviews with written text** (about 42% of all reviews). Time = when the customer answered. Language `pt`. Duplicate review ids (the same id on different orders) are made unique. |

All ids are upper-cased because the cleaner normalises keys that way.

### Labels: what is real and what is weak
* **Sentiment** comes from the customer's own **star rating** (1 and 2 negative, 3 neutral, 4 and 5 positive). This is real signal. About 12,000 reviews (a stratified sample) are used to train the model; the other ~31,000 are held out and scored against their real stars.
* **Themes** (late delivery, damaged, wrong item, ...) come from **Portuguese keyword rules** (`NEGATIVE_THEMES`, `POSITIVE_THEMES` in `olist.py`; accents are folded so "não" and "nao" match). These are *weak labels*, not human annotation: the "theme accuracy" below measures agreement with the rules. A theme with fewer than 30 rule matches (double charge, payment failure, app crash) is folded into the general negative theme because a model cannot learn it.
* The honest evaluation is the **independent challenge set** of 33 hand-written Portuguese reviews (`contracts\datasets\olist\nlp_challenge_set.csv`) that no rule or training row came from.

### Contract overrides: one product, different data
A dataset may bring its own contract files. `contracts.py` now looks, for every contract file, first in the folder named by the environment variable `VOICESAGE_CONTRACTS_OVERRIDE` (set by `realdata build`), then in `contracts\`. Olist's folder `contracts\datasets\olist\` holds three files that differ and nothing else:
* `source_contracts.yaml`: same seven tables and columns; Brazilian regions, the 12 categories, one channel (Marketplace), payment methods, language `pt`; `unit_cost` may be empty; `currency: BRL`; `intelligence: {risk_mode: exposure}`; which categories feed the five shopper-type features of the segmentation.
* `monitoring.yaml`: the weekly-volume check is switched off (the last weeks of the Olist extract are sparse by construction); data age is not checked against the clock.
* `nlp_challenge_set.csv`: the Portuguese challenge set.
The API serves several datasets in one process, so it applies the right override **per request** (a context variable in `contracts.py` set by `api/datasets.py`).

### Revenue exposed instead of revenue at risk
On the simulated data the platform measures how much less likely a customer is to buy again after a bad experience (the *retention gap*) and prices it. On Olist only **1.7% to 3%** of customers ever buy twice, so the gap cannot be measured (its 95% interval always includes zero). Instead of publishing noise as a number, the real dataset's contract selects `risk_mode: exposure`: each theme is priced as **revenue exposed**, the annual run-rate value of the orders whose reviews raised that theme. It is a size-of-the-problem measure, **not** a claim that this revenue will be lost. The dashboard and reports use the words *Revenue exposed* and hide the retention-gap columns for this dataset. Priority = exposed revenue x negative rate x fixability, so *Late delivery*, the most-mentioned complaint, ranks first (priority 100, about R$ 453,000 a year exposed over the whole history).

### Several datasets in one API (`api/datasets.py`)
`GET /api/v1/datasets` lists them (id, label, currency, language, refreshable, attribution). Any request may send `X-Dataset: olist`; without it the primary (simulated) dataset answers. Each dataset has its own `Db`, on-demand intelligence (`Live`), issue tracker (`issues.db`), cache and refresh job. A fixed historic dataset has `refreshable: false`, so `POST /admin/refresh` returns 409 for it. The endpoint code did not change: `db`, `live`, `store` and `job` became small proxies that forward to the dataset of the current request. `/data/status` now carries the dataset card; KPIs with no value in the data, or listed as unavailable in the dataset card (return rate for Olist), are not returned.

### Dashboard changes
* **Dataset** box in the menu (shown only when more than one dataset exists); switching reloads the page so no number from the other dataset can remain on screen.
* Currency and number format come from the dataset (rupees with lakh/crore, or reais with K/M); a **Real data** tag in the header; the licence credit for Olist.
* Wording follows the dataset (*Revenue exposed*, no retention-gap columns); the Voices page lists the languages of the dataset; Portuguese is named in language filters.
* No Refresh button on a historic dataset.

### Small fixes the real data exposed
* `warehouse/tests.py`: a data test over an empty table (no tickets) produced NULL and crashed the test run; NULL now counts as 0 violations. Two intelligence tests no longer fail when no theme has any exposure.
* `mining/segmentation.py`: the five shopper-type features were hard-wired to the Indian category names; the category behind each slot is now read from the contract.
* `nlp/topics.py`: topic discovery asked for 100 topics even for tiny datasets; it now caps the number of topics at what the data can support.
* `intelligence/risk.py` and `api/live.py`: the segment table keeps its columns when empty.
* `mining/phase2.py`: no more divide-by-zero warnings for KPIs with no data.

### Measured results (Olist, one full run)
| Item | Result |
|---|---|
| Rows in (customers, products, orders, order lines, deliveries, tickets, feedback) | 96,096; 32,951; 99,441; 102,425; 99,441; 0; 43,465 |
| Rows quarantined | 200 reviews (near-duplicates, spam-like text, phone/e-mail masked); no other table lost a row |
| Clean-layer contract violations | 0 |
| Warehouse data tests | 87 of 87 pass |
| Sentiment, held-out real reviews (31,326) | accuracy 0.80, macro-F1 0.65 (a rule-based word list scores 0.43) |
| Sentiment, hand-written Portuguese challenge set | accuracy 0.85 (word list 0.55) |
| Theme accuracy against the keyword rules (held-out) | 0.75 (macro-F1 0.38; the rare themes are hard) |
| Language detection (Portuguese vs the rest, rule-based) | 87% of reviews recognised as Portuguese; the review's stored language label (`pt`) is what the dashboard filters use |
| Monitoring | OK |
| Top priorities | Late delivery, Wrong item delivered, Damaged on arrival, Poor product quality, Support not responding |
| Surge alerts | 99 over the data (March 2017 to August 2018) |
Medium-confidence predictions are the weak point: accuracy is 0.97 above 0.9 confidence, 0.85 for 0.7 to 0.9, and 0.59 for 0.5 to 0.7.

### Files added or changed
| File | Purpose |
|---|---|
| `src/voicesageai/realdata/__init__.py`, `olist.py`, `__main__.py` | The Olist adapter (fetch, convert, label) and its command-line tool (`fetch`, `prepare`, `build`). |
| `src/voicesageai/contracts.py` | Contract files can be overridden per dataset (environment variable or per-request context). |
| `src/voicesageai/api/datasets.py` | Registry of datasets, request-scoped proxies, the "no refresh" stand-in. |
| `src/voicesageai/api/app.py`, `live.py` | `GET /datasets`, dataset-aware status, KPI hiding, exposure mode in date-range intelligence. |
| `src/voicesageai/intelligence/risk.py`, `run.py` | `risk_mode` (retention gap or exposure), currency and wording in the report. |
| `src/voicesageai/nlp/preprocess.py`, `lexicon_sentiment.py` | Portuguese language detection and sentiment words (accented and unaccented). |
| `src/voicesageai/nlp/topics.py`, `mining/segmentation.py`, `mining/phase2.py`, `warehouse/tests.py` | The fixes listed above. |
| `src/voicesageai/pipeline.py`, `quality/policy.py`, `org.py`, `ops/monitor.py`, `warehouse/build.py`, `warehouse/kpi.py`, `intelligence/recommend.py`, `nlp/run.py` | Read contract files through `contract_path()` so overrides apply. |
| `contracts/datasets/olist/` (`source_contracts.yaml`, `monitoring.yaml`, `nlp_challenge_set.csv`) | The Olist overrides. |
| `contracts/dq_policy.yaml` | Accepts `pt` / Portuguese as a language name. |
| `dashboard/src/App.jsx`, `api.js`, `format.js`, `refresh.jsx`, `styles.css`, `pages/Overview.jsx`, `Priorities.jsx`, `Segments.jsx`, `Issues.jsx`, `Voices.jsx` | Dataset switch, currency and wording, no refresh on historic data. |
| `tests/test_realdata.py` | 11 tests: adapter mapping, star and keyword labels, categories, contract override, Portuguese detection, full pipeline on a miniature Olist, API serving both datasets without mixing them. |

### Known limitations
* Olist is **Brazilian, Portuguese and 2016 to 2018**. It is real, but it is not Indian retail and it is not current; there is no "up to now" for it.
* No support tickets, returns, NPS or product cost exist in Olist, so those parts of the platform are empty for it (hidden, not faked).
* Themes are keyword-rule labels, so theme results are weaker evidence than sentiment results (which use real stars). Rare themes (payment, app problems) are not learnable here.
* Revenue is *exposed*, not *at risk*: with about 3% repeat buyers a loss cannot be measured.
* Only reviews with text are used (about 42%); customers who rate without writing are not heard. Olist anonymised the data and replaced store names; reviews are as written (personal data masking still runs).
* Language detection of Portuguese is rule-based and short reviews ("Recomendo") can be read as English; the stored language label is not affected.
* Licence: Olist data is CC BY-NC-SA 4.0: **non-commercial**, credit Olist, share derivatives under the same licence. Do not use the real dataset in a commercial product without checking the licence.

---

## 4m. Stronger decision logic (step 3)

The platform now answers four harder questions. The code is in `src/voicesageai/decision/`; the pipeline runs it as step 9b right after intelligence, and the dashboard shows it on the new **Decisions** page.

**What each file does**

| File | Purpose |
|---|---|
| `decision/causal.py` | Estimates how much a problem (theme) lowers the chance of a repeat purchase. Compares customers who hit it with similar customers who did not (same region, channel, category, order size, past behaviour; only facts known before the order). Main method AIPW (doubly robust) with a confidence interval; a 1:5 matching estimate and a stratified gap are cross-checks. Reports balance (SMD) and an E-value (how strong a hidden factor would need to be to erase the result). |
| `decision/whatif.py` | "What if we fix this?" Monte Carlo (4,000 draws) over the effect's uncertainty: revenue recovered per year (mean, p10, p90), optional net value, return and break-even fix share. Also ranks fixes. |
| `decision/forecast.py` | Weekly volume per theme, damped-trend smoothing with a rolling backtest and honest out-of-sample coverage. Warns of a surge only when the high forecast is at least 1.5x the 12-week median and the median forecast also rises. |
| `decision/rootcause.py` | Finds where a theme concentrates (region, city, courier, channel, category, brand, payment, and pairs of those), using a hypergeometric test with false-discovery control; a pair must beat both parts. Produces plain sentences such as "late delivery is concentrated in courier X in city Y". |
| `decision/quotes.py` | Picks a few diverse, representative customer quotes for a question or filter (TF-IDF words, or the stored multilingual embeddings when the transformer is active; MMR removes near-duplicates). |
| `decision/run.py` | Runs all of the above, writes warehouse tables `causal_effects`, `theme_forecast`, `theme_forecast_series`, `root_causes`, and `decision_report.md`. |
| `warehouse/tests.py` (`decision_tests`) | 6 automatic data tests for the new tables. |
| `api/app.py`, `api/auth.py` | New endpoints under `/api/v1/decision/` (`causal`, `whatif`, `whatif/rank`, `forecast`, `forecast/series`, `rootcauses`, `quotes`). Quotes need the review-text permission and are audit-logged like Voices. |
| `dashboard/src/pages/Decisions.jsx` | The Decisions page: what-if sliders, causal table, forecast chart, root causes, quotes. |

**Results on the simulated data (honest numbers)**: the measured effects follow the planted ones (rank correlation 0.69 for AIPW, 0.73 for the simple stratified gap, 0.63 for matching); root-cause search found 14 of 21 planted attributes; three rare themes have too few orders to measure; forecasts beat a naive guess only for the steadier themes.

**How to run (PowerShell)**

```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
python -m voicesageai.ops.scheduler --raw data\raw --data data --truth data\ground_truth --annotations data\annotations\annotations.csv   # step 9b runs automatically
$run = (Get-Content data\current.json | ConvertFrom-Json).processed
type "data\$run\decision_report.md"
python -m voicesageai.api --db data\current.json   # then open the dashboard and click Decisions
python -m pytest -q tests\test_api.py -k decision
```


## 4n. Ask your data (step 4)

A question box in plain English: **Ask** in the sidebar (second item). It runs entirely on your machine with no outside AI service, and it never turns the question into free-form SQL. The question is matched to one of a fixed set of checked lookups, and every answer shows how it was understood, the numbers, any caveats and the table they came from.

**What it can answer**

| Kind | Example | Source |
|---|---|---|
| What to fix first | "What should we fix first?", "top 5 problems" | `priority_scores` |
| Revenue at risk | "How much revenue is at risk from late delivery?" | `revenue_at_risk` |
| What-if | "What if we fix half of late delivery?" | `revenue_at_risk`, `causal_effects` |
| Alerts | "Is anything surging right now?" | `emerging_alerts` |
| Forecast | "Will payment failures go up next month?" | `theme_forecast` |
| Where it concentrates | "Which courier causes late delivery?" | `root_causes` |
| Effect on repeat purchases | "Does a slow refund really hurt repeat purchases?" | `causal_effects` |
| Customer quotes | "What are customers saying about damaged packaging?" | review text (needs the text permission) |
| KPIs | "What is net revenue in the South?" | `kpi_monthly` (needs the company permission) |
| Sentiment, mentions, trend | "How are customers feeling lately?", "How many mention refunds in the last 3 months?" | `fact_feedback_nlp`, `theme_monthly` |

**Files**

| File | Purpose |
|---|---|
| `src/voicesageai/ask/__init__.py` | Public entry points (`understand`, `answer`, `Vocab`). |
| `src/voicesageai/ask/understand.py` | Reads the question: which problem (by its name, everyday words and rarity of the words), which KPI, region/channel/category filters, time window ("last 3 months"), fix share ("half", "30%"), then picks the intent by weighted patterns. Pure functions, no database. |
| `src/voicesageai/ask/answer.py` | One function per intent. Uses only the current user's allowed themes, leaves out a month that is still in progress, and wraps each answer with its source and caveats. |
| `src/voicesageai/api/app.py` (`GET /api/v1/ask?q=`) | The endpoint. Needs a signed-in user; the call is in the access log like every request. |
| `dashboard/src/pages/Ask.jsx` | The Ask page: box, example questions, the last 8 answers. |
| `tests/test_ask.py`, `tests/test_api.py` | 15 question-reading and permission tests, plus an end-to-end check that the answer equals the Priorities page. |

**Safety**: department accounts only get answers about their own problems; KPIs need the company permission; quotes need the review-text permission; a question that is not understood gets a short list of examples instead of a guess.

**Run it (PowerShell)**

```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
python -m pytest -q tests\test_ask.py
python -m voicesageai.api --db data\current.json   # open the dashboard, click Ask
```

## 4o. Production quality (step 5)

Five changes that move the platform from "runs on my laptop" toward "can be left running". What was and was not proven is stated for each.

| Change | What it does | Proven how |
|---|---|---|
| **Sessions in a database** | Login sessions live in `data/sessions.db` (SQLite). A restart or redeploy no longer signs everyone out. Only a hash of each token is stored. | Automatic test: sign in, build a new server object on the same file, still signed in; logout removes it. |
| **Single sign-on** | OpenID Connect (Microsoft Entra ID, Google Workspace, Okta, Keycloak...). Code flow with PKCE, signature, issuer, audience, expiry and nonce checks. Only people who already have an account with a matching, verified email can sign in; role and department come from that account. | 11 automatic tests against a stand-in identity provider (wrong audience, expired, replayed, unknown or disabled account, wrong domain) and one real-browser test. **Not tested against a real provider** (Entra, Google...); expect to adjust `sso.json` once. |
| **HTTPS** | `--ssl-certfile/--ssl-keyfile` to serve HTTPS directly, `--behind-proxy` to trust a reverse proxy, a Caddy overlay for automatic certificates, and an HSTS header that is only sent over HTTPS. | Header and flag checks tested. **A real certificate and Caddy were not run.** |
| **Browser tests** | 16 Playwright tests drive the real dashboard in Chromium: sign-in, wrong password, reload keeps the session, every page opens without errors, Ask, the what-if slider, viewer rights, phone layout, single sign-on. | Run for real (all pass). |
| **Docker** | Multi-stage image (builds the dashboard itself), loopback-only port by default, scheduler service, HTTPS overlay, secrets from environment variables. CI builds the image and runs the browser tests. | **Not built here (no Docker available).** The first `docker compose build` is the real test; fix what it reports. |
| **Alerts to Slack and email** | After a run is published, urgent problems and likely surges are sent once, then repeated only after 7 days (or if worse). Department emails are routed by owner. No review text or customer details are sent. | Tested with a stand-in Slack server and a stand-in mail server. |
| **Fewer repeated loads** | A scheduled run is skipped when the raw feed, annotations, contracts and code are unchanged (`--rerun` forces it). Review embeddings are remembered in `data/cache`, so a daily transformer run only embeds new reviews. | Automatic tests for both. **The warehouse is still rebuilt in full** when the data changes; true row-by-row incremental loading and PostgreSQL are not done. |

**New and changed files**

| File | Purpose |
|---|---|
| `src/voicesageai/api/auth.py` | `SessionStore` (SQLite sessions), `Keyring.issue` and `user_by_email`, HSTS header, public SSO routes. |
| `src/voicesageai/api/sso.py` | The OpenID Connect client: sign-in start, answer check, domain filter. |
| `src/voicesageai/api/app.py` | `GET /api/v1/sso/login` and `/sso/callback`, `sso` in `/health`, session file wiring. |
| `src/voicesageai/api/__main__.py` | `--ssl-certfile`, `--ssl-keyfile`, `--behind-proxy`. |
| `src/voicesageai/ops/users.py` | An optional `email` per user, `set-email` command. |
| `src/voicesageai/ops/notify.py` | Slack/email alerts, once-only rules, `--dry-run`. |
| `src/voicesageai/ops/scheduler.py` | Input fingerprint and skip-if-unchanged, alerts after publish, embedding cache folder. |
| `src/voicesageai/nlp/embed.py` | `CachedEncoder` can remember embeddings in a SQLite file. |
| `dashboard/src/auth.jsx`, `dashboard/src/App.jsx` | "Sign in with single sign-on" button and the return from the provider. |
| `tests/e2e/test_dashboard.py` | The browser tests. |
| `tests/test_sso.py`, `tests/idp_stub.py`, `tests/test_https.py`, `tests/test_ops.py`, `tests/test_nlp.py` | Automatic tests for the above. |
| `Dockerfile`, `docker-compose.yml`, `docker-compose.https.yml`, `deploy/Caddyfile`, `.dockerignore` | Container build and HTTPS front door. |
| `.github/workflows/ci.yml` | CI: tests, browser tests, Docker build. |
| `requirements.txt`, `requirements-dev.txt`, `pyproject.toml` | PyJWT (single sign-on) and Playwright (browser tests). |

**One-click start (Windows)**: double-click `start_voicesageai.bat` in the project folder. It starts the API and dashboard in a window called "VoiceSageAI server" (close that window to stop it), waits until it answers, and opens your browser at http://127.0.0.1:8000. If it is already running it only opens the browser. It needs `.venv` and a published run (`scripts\refresh_data.bat` builds one); otherwise it tells you what to do. For another port: `start_voicesageai.bat 8010`.

**How to use it (PowerShell)**

```powershell
cd D:\VoiceSageAI
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt                          # adds PyJWT
# 1. Browser tests (once: install the test browser)
pip install playwright; python -m playwright install chromium
python -m pytest -q tests\e2e
# 2. Alerts: copy docs\examples\notify.json to data\notify.json, edit it, set the secret, then preview
$env:VOICESAGE_SLACK_WEBHOOK = "https://hooks.slack.com/services/..."
python -m voicesageai.ops.notify --data data --dry-run
# 3. Single sign-on: create data\sso.json (see src\voicesageai\api\sso.py), link accounts, restart the API
python -m voicesageai.ops.users set-email --username maya --email maya@yourcompany.com
# 4. HTTPS on one computer with Docker
docker compose -f docker-compose.yml -f docker-compose.https.yml up -d --build
```

## 4p. Did the fix work? (closing the loop)

The Decisions page looks forward (what a fix would be worth). This looks back: once an issue is marked **In process** or **Resolved** on the Issues page, the platform checks whether the problem really became less common afterwards.

**How it decides**
* The fix window comes from the issue's saved status history. Because people usually record a change after the fact, the status buttons now have an optional **"Fix took effect on"** date; when given it is used instead of the click time.
* Mentions per 100 reviews are compared for up to 8 complete weeks before the fix started and up to 8 complete weeks after it finished (rollout weeks are left out; the newest incomplete week is never used). Rates, not counts, so a busier week is not mistaken for more problems.
* An exact test and an interval for the change (rate ratio) give one of: **Improved**, **Got worse**, **No clear change**, **Too early** (fewer than 3 complete weeks after) or **Too few mentions** (fewer than 10 before).
* Check against a control: the same change is computed for all other complaint themes together. If they moved by a similar amount, the result is marked as possibly a general shift (season, campaign), and the wording says so.

**Where you see it**: a "Did the fix work?" line on each In-process or Resolved issue (Issues page), a "Did past fixes work?" table (Decisions page), and Ask ("did fixing late delivery work?", "has refund delay improved since we fixed it"). API: `GET /api/v1/decision/impact[?theme=]`.

**Measured on the simulated data (your published run)**
* Pretending each planted problem was fixed on its end date, **9 of 13 were judged Improved**; the four misses were small or narrow problems (for example one earphone batch, or a one-month payment gateway issue with 18 mentions) that cannot be seen company-wide.
* On **175 dates where nothing had changed**, only **3%** were wrongly flagged as improved or worse (about the 5% expected by chance).

**Honest limits**: it is a before-and-after comparison, not an experiment. Anything else that changed at the same time is invisible, so the wording says "fell after the fix", never "the fix caused it". Small problems and recent fixes get "too few" or "too early".

| File | Purpose |
|---|---|
| `src/voicesageai/decision/impact.py` | Fix window from history, weekly rates, exact test, control check, sentences, planted-issue validation. |
| `src/voicesageai/api/issues.py` | `effective_date` on status changes (old `issues.db` files are upgraded automatically), `timeline()`. |
| `src/voicesageai/api/app.py` | `GET /decision/impact`; the status endpoint accepts and validates `effective_date`. |
| `src/voicesageai/ask/answer.py`, `ask/understand.py` | The "did it work" question type. |
| `dashboard/src/pages/Issues.jsx`, `Decisions.jsx` | Date field, verdict line, past-fixes table. |
| `tests/test_impact.py`, `tests/test_api.py`, `tests/test_ask.py` | 8 unit tests (drop, flat, worse, too early, too few, rollout, confounded, incomplete week, history windows, dated status change, old-file upgrade), an API test and question-reading tests. |

**Try it (PowerShell)**: start the app (`start_voicesageai.bat`), open **Issues**, set *Late delivery* to **In process** with a "Fix took effect on" date about 3 months ago, then **Resolved** with a date about 6 weeks ago. Open **Decisions** or ask "did fixing late delivery work?".

## 5. What is next
Phases 0 to 6 are finished. The roadmap is complete; remaining work is outside the synthetic build:
* Evaluate on a real public review dataset and re-tune thresholds.
* Replace simulated annotation with real annotators and measure agreement.
* Build and test the Docker image, add TLS and single sign-on in front.
* Add browser tests for the dashboard and code-split the bundle.

---

## 6. Repository layout
```
VoiceSageAI/
|-- Dockerfile  docker-compose.yml  .dockerignore
|-- README.md  requirements.txt  requirements-dev.txt  pyproject.toml  Makefile  .gitignore
|-- .github/workflows/ci.yml
|-- contracts/            source_contracts.yaml  theme_taxonomy.yaml  planted_issues.yaml  dq_policy.yaml
|                     kpi_definitions.yaml  nlp_challenge_set.csv  actions.yaml  monitoring.yaml  access.yaml
|                     datasets/olist/  (source_contracts.yaml  monitoring.yaml  nlp_challenge_set.csv: overrides for the real data)
|-- docs/                 problem_framing.md  kpi_dictionary.md  source_schema.md  data_generation.md
|                         data_profile.md  data_quality_report.md  warehouse_schema.md  eda_report.md  model_card.md  nlp_report.md  intelligence_report.md
|                         runbook.md  limitations.md  findings.md  method_card_intelligence.md  monitoring_report.md
|-- scripts/              render_schema_docs.py  profile_synthetic_data.py
|                         query_warehouse.py  render_warehouse_docs.py
|-- src/voicesageai/
|   |-- contracts.py  pipeline.py
|   |-- generator/        config  world  lexicon  textgen  simulate  dirty  cli  __main__  packs/ (bn mr te ta gu ur kn or_ ml pa)
|   |-- ingestion/        landing.py  loader.py
|   |-- quality/          contract_check  policy  text  cleaner  evaluate  report
|   |-- warehouse/        engine  build  tests
|   |-- mining/           segmentation  eda  phase2
|   |-- nlp/              preprocess  lexicon_sentiment  lexicon_indic  annotate  models  topics  evaluate  run
|   |-- intelligence/     join  risk  priority  emerging  recommend  run
|   |-- api/              app  db  schemas  auth  live  issues  refresh_job  datasets  __main__
|   |-- realdata/         olist  __main__  (fetch, convert and label the real Olist dataset)
|   |-- ops/              monitor  scheduler  refresh  users  keys  demo
|-- scripts/              refresh_data.bat  schedule_refresh.ps1  profile_synthetic_data  query_warehouse  render_*_docs
|-- warehouse/            staging/*.sql  marts/*.sql  nlp_theme_monthly.sql
|-- tests/                conftest  test_contracts  test_generator  test_text
|                         test_ingestion  test_cleaner  test_pipeline  test_phase2  test_nlp  test_intelligence  test_api  test_ops  test_multilingual  test_realdata
|-- data/                 raw/  ground_truth/  landing/  processed/  quarantine/  warehouse.duckdb
|                         (all generated and git-ignored)
|-- data_real/            olist_source/  raw/  ground_truth/  annotations/  runs/  current.json  dataset.json  (real data, git-ignored)
|-- dashboard/            package.json  vite.config.js  index.html  src/ (App, pages/*.jsx)  dist/ (built)
```

---

## 7. Dependencies and tooling
| File | Role |
|---|---|
| `requirements.txt` | What the code needs to run today: **pandas, numpy, pyyaml, scikit-learn, scipy, fastapi, uvicorn, duckdb** (scikit-learn is needed for Phase 3; if it is missing the pipeline skips the NLP step; DuckDB is optional at run time: the pipeline falls back to SQLite) |
| `requirements-dev.txt` | Adds **pytest** (tests) and **ruff** (lint and format) |
| `pyproject.toml` extras | Installed per phase: `".[nlp-deep]"` (BERTopic, transformers, torch: optional transformer upgrades), `".[api]"` (FastAPI, uvicorn, httpx; already in requirements.txt) |

Tested with Python 3.10 (pandas 2.3.3, numpy 2.2.6) and Python 3.13 (pandas 2.2.3, numpy 2.1.3). `pandas` is pinned below 3 because pandas 3.x has not been tested with this project and its newest Windows builds are the ones most often blocked by security policies (see 4.7.1).


---

## 4l. Better language understanding (step 2)

What was added and why:

* **Language-ID model** (`nlp/langid.py`, `langid_model.npz`): trained on the real IndicSentiment reviews. Script rules could not tell Assamese from Bengali or Bodo from Hindi. Held-out accuracy 99.97% over 13 languages. The pipeline uses it only to separate Hindi from Marathi (the data contract has no Assamese or Bodo).
* **Multilingual transformer** (`nlp/embed.py`): a frozen encoder plus logistic regression behind the same interface as the TF-IDF model. Optional. `python -m voicesageai.realdata india --transformer` compares the two, including training on English only and scoring Indian languages. On the real reviews it scored 0.884 against 0.861 for TF-IDF, and 0.864 when trained on English only and scored on Indian languages (TF-IDF: 0.496); it is weak only on Bodo (0.57 against 0.84), which the encoder does not cover. It is now the pipeline's default text model: the transformer where it is better, TF-IDF for languages where it is not (decided per language on held-out annotated rows), and TF-IDF for the whole run if the transformer cannot load. Force TF-IDF only with `--nlp-model tfidf`. See `docs/runbook.md`.
* **Romanised text**: the benchmark types the real reviews in Latin letters. A model trained on native script only falls from 0.86 to 0.49; training on both gives 0.84 on romanised text and no loss on native script.
* **Aspect-level sentiment** (`nlp/aspects.py`): "delivery was fast but packaging was bad" becomes one positive and one negative. On 20 hand-written mixed reviews the F1 is 0.64, against 0.34 for one label per review.

Run steps are in `docs/runbook.md`; per-file notes are in `docs/FILE_GUIDE.md` (nlp section).
