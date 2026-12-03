# VoiceSageAI runbook

Audience: the person who keeps the system running. Commands are PowerShell from the project root with the virtual
environment active (`.\.venv\Scripts\Activate.ps1`). On macOS/Linux use `export PYTHONPATH=src` and `python`.

## 1. What runs
| Piece | Command | Where state lives |
|---|---|---|
| Scheduled pipeline | `python -m voicesageai.ops.scheduler ...` | `data/runs/<id>/`, `data/current.json`, `data/ops.log`, `data/monitoring/history.jsonl` |
| API + dashboard | `python -m voicesageai.api --db data/current.json` | read-only; reopens by itself when `current.json` changes |
| Users | `python -m voicesageai.ops.users create|list|set-password|disable|enable` | `data/users.json` (password hashes only) |
| API keys (scripts only) | `python -m voicesageai.ops.keys create|list|revoke` | `data/api_keys.json` (hashes only) |
| Audit log | written by the API | `data/audit.log` (JSON lines) |

## 2. Daily operation
1. A scheduled task runs the scheduler (section 7). Exit codes: **0** published, **1** failed after retries,
   **2** held back because monitoring said ALERT, **3** another run is in progress.
2. Open the dashboard **Health** tab (admin user) or read `data/runs/<id>/processed/run_<id>/monitoring_report.md`.
3. Status meaning: OK within thresholds; INFO context only; **WARN** look at it this week; **ALERT** act before trusting numbers.

## 3. When a run fails (exit 1)
* Read the last lines of `data/ops.log` (`event`: `attempt_failed`, `failed`) and the traceback of the newest folder in `data/runs/`.
* The API keeps serving the previous run; nothing is damaged by a failed run.
* Common causes: raw files missing or renamed (ingestion error names the file), scikit-learn missing (NLP step skipped, monitoring then WARNs), disk full, DuckDB file locked by another program.
* Fix the cause and re-run the scheduler. Re-running is safe; every attempt has its own folder.

## 4. When a run is held (exit 2)
Monitoring raised ALERT, so the run was kept but **not** published. Open its `monitoring_report.md`, find the ALERT rows:
| Row | Likely cause | Action |
|---|---|---|
| source sync lag | an upstream extract stopped | fix the extract, re-run |
| volume / quarantine rate | schema change or a broken feed | inspect `quarantine/`, fix the source or the cleaning rule |
| PSI language / sentiment | real shift or a bad feed | check a sample of recent rows; retrain if the shift is real |
| challenge-set accuracy below 0.75 | model no longer fits the language | retrain with fresh annotations, re-check `docs/model_card.md` |
If you have verified the data is fine: `python -m voicesageai.ops.scheduler ... --force` publishes anyway (logged).

## 5. Users, passwords and API keys
* Add a person: `python -m voicesageai.ops.users create --username maya --role analyst` (asks for a password of 10+ characters).
* Department people: `... users create --username raj --role dept_head --department "Logistics" --full-name "Raj Mehta"`. Later, admins add, edit, disable and reset passwords in the Users tab. Department heads set issue status in the Issues tab; history is in `data/issues.db`.
* Forgotten password: `python -m voicesageai.ops.users set-password --username maya`. Leaver: `disable --username maya` (takes effect immediately, including open sessions).
* Sessions last 8 hours and end at API restart. Five wrong passwords lock a user name for 15 minutes; failed and successful sign-ins are in the audit log.
* Scripts: `python -m voicesageai.ops.keys create --name job --role viewer` prints a key **once**; send it as `Authorization: Bearer <key>`.
* Roles: viewer = KPIs, themes, priorities, alerts, actions, segments; analyst = + review text and CSV export; admin = + Health, runs, audit.
* Keep the data current: the **Refresh data** button (admins) or `scripts\refresh_data.bat`; `scripts\schedule_refresh.ps1` creates a daily Windows task. Both run `python -m voicesageai.ops.refresh --engine sqlite` regenerates the feed through this minute and runs the scheduler; schedule it daily instead of the plain scheduler command if the source is the simulator. Exit codes are those of the scheduler.
* Rotate a key: create the new one, hand it over, then `revoke --id <id>`. User and key files reload without a restart.
* A lost key cannot be recovered (only its hash is stored); revoke and re-issue.
* Rate limit: 120 requests per minute per key (`contracts/access.yaml`); excess gets HTTP 429 with `Retry-After`.
* Without a users or key file the API refuses to listen on anything but 127.0.0.1.

## 6. Thresholds
All in `contracts/monitoring.yaml` (freshness, volume, quarantine rate, PSI 0.10/0.25, challenge accuracy 0.75, low-confidence and unseen-word rises). They were tuned on the synthetic data (seed 42). On real data run a few weeks in WARN-only mode, then tighten.

## 7. Scheduling on Windows
```powershell
schtasks /Create /SC DAILY /ST 02:00 /TN "VoiceSageAI daily" /TR "powershell -NoProfile -Command \"cd D:\VoiceSageAI; .\.venv\Scripts\python.exe -m voicesageai.ops.scheduler --raw data\raw --data data --truth data\ground_truth --annotations data\annotations\annotations.csv\""
schtasks /Run /TN "VoiceSageAI daily"      # test it now
schtasks /Delete /TN "VoiceSageAI daily"   # remove
```
Optional notifications: set the environment variable `VOICESAGE_WEBHOOK` to a URL that accepts a JSON POST; `published`, `held` and `failed` events are sent there (best effort).

## 8. Backup and restore
Back up `data/runs/`, `data/current.json`, `data/users.json`, `data/issues.db`, `data/api_keys.json`, `data/annotations/` and `data/monitoring/history.jsonl`. To restore a previous run, copy its folder back and edit `current.json` (`warehouse` and `processed` paths); the API picks it up within seconds. The scheduler keeps the newest 5 runs (`--keep`).

## 8b. One-click start
Double-click `start_voicesageai.bat` (project root): starts the API and dashboard, waits for it, opens the browser. Close the "VoiceSageAI server" window to stop. Needs `.venv` and `data\current.json`.

## 9. Docker and HTTPS (written but not built in the authoring environment)
```powershell
docker compose build                       # builds the dashboard inside the image; add  --build-arg TRANSFORMER=1  for the transformer (about 2 GB)
docker compose run --rm api python -m voicesageai.ops.users create --username admin --role admin
docker compose run --rm scheduler          # needs data/raw, data/ground_truth, data/annotations in ./data
docker compose up -d api                   # http://127.0.0.1:8000 on this computer only, health check built in
```
* The container runs as a non-root user. The port is published on loopback only; to let other people in, use HTTPS:
  `$env:DOMAIN = "voicesage.example.com"; docker compose -f docker-compose.yml -f docker-compose.https.yml up -d`. Caddy gets and renews the certificate (ports 80 and 443 must reach this machine). Without `DOMAIN` it serves `https://localhost` with a local certificate.
* Without Docker: `python -m voicesageai.api --db data\current.json --ssl-certfile cert.pem --ssl-keyfile key.pem`, or behind your own proxy `--behind-proxy 10.0.0.5` so lockouts and the access log see real client addresses.
* Secrets (`VOICESAGE_SLACK_WEBHOOK`, `VOICESAGE_SMTP_PASSWORD`, `VOICESAGE_SSO_SECRET`) come from the environment, never from files.
* Verified: the YAML parses and the settings are consistent. **Not verified:** the image build and Caddy. Treat the first build as the test.

## 9b. Single sign-on
1. Register an application with your identity provider (Microsoft Entra ID, Google Workspace, Okta, Keycloak). Redirect address: `https://<your host>/api/v1/sso/callback`. Note the issuer, client id and client secret.
2. Copy `docs/examples/sso.json` to `data/sso.json` and edit it; put the secret in `VOICESAGE_SSO_SECRET`. `pip install PyJWT[crypto]` (already in `requirements.txt`).
3. Link each person who may sign in: `python -m voicesageai.ops.users set-email --username maya --email maya@yourcompany.com`. Anyone without a linked account is refused with a clear message; SSO never creates users or roles. Disabling the account (`disable`) blocks both passwords and SSO.
4. Restart the API. The login page now shows "Sign in with single sign-on". Passwords keep working; to require SSO only, disable password users except one break-glass admin.
Troubleshooting: the page returns with a red message; the access log (`data/audit.log`) shows the user or `sso:<email>` for each attempt. "Could not be verified" usually means a wrong issuer, client id or redirect address.

## 9c. Alerts to Slack and email
Copy `docs/examples/notify.json` to `data/notify.json`, set `VOICESAGE_SLACK_WEBHOOK` and/or `VOICESAGE_SMTP_PASSWORD`, then preview with `python -m voicesageai.ops.notify --data data --dry-run`. After each published run the scheduler sends urgent recommendations and forecast surges: once, then again only after `cooldown_days` or if severity rises. Department heads get only their department when listed under `by_department`. Failures never stop a run; read `data/ops.log` (`notify_failed`). Messages carry no review text.

## 9d. Faster scheduled runs
* If the raw feed, annotations, contracts and program code are identical to the published run, the scheduler logs `unchanged` and exits 0 without running. `--rerun` forces a run.
* Embeddings are remembered in `data/cache/embeddings_*.sqlite` (hashes, no review text). Delete the folder to start fresh; changing the model starts a separate cache.

## 10. Security notes
Passwords (scrypt) and keys are stored hashed; sessions are stored in `data/sessions.db` as hashes and survive restarts; text and export access is scoped and written to the audit log; responses carry CSP and no-store headers, plus HSTS over HTTPS; the database is opened read-only; all SQL identifiers are whitelisted and values bound. Single sign-on checks signature, issuer, audience, expiry, nonce and PKCE. Not covered: per-row permissions, key expiry, a hosted database, and login lockout counters surviving a restart.

## Refresh from the dashboard
* Admin only. `POST /api/v1/admin/refresh` starts the refresh as a child process (one at a time, 45 minute limit); `GET /api/v1/data/status` shows the state. A failed or held-back run leaves the previous data in place and shows the reason and the last log lines.
* The scheduled task and the button share the pipeline lock, so they cannot run at the same time; the second one reports that another refresh is running.
* Scheduled-task output: `data\refresh_task.log`.

## Real data (Olist)
* Build or rebuild: `python -m voicesageai.realdata build` (about 5 to 10 minutes). It uses the same lock, retries-off safe publish and monitoring as the scheduled run, writes to `data_real\`, and publishes `data_real\current.json`. A failed build leaves the previous real data in place; read `data_real\ops.log`.
* The API finds `data_real\current.json` by itself at start-up; restart the API after the **first** build. A later rebuild is picked up without a restart.
* Real data is a fixed historic extract: it is not touched by the Refresh data button or by `scripts\refresh_data.bat`.
* Remove it with `Remove-Item -Recurse -Force data_real`. Issues raised on the real dataset live in `data_real\issues.db`.
* Contract files that differ for the real dataset are in `contracts\datasets\olist\`. Set `VOICESAGE_CONTRACTS_OVERRIDE` to that folder when running pipeline steps by hand against `data_real`; the `realdata build` command does it for you.

## Real Indian-language benchmark (IndicSentiment)

```powershell
pip install huggingface_hub pandas pyarrow
python scripts\fetch_indic_sentiment.py          # downloads to data_real\india_source
python -m voicesageai.realdata india              # writes data_real\india_benchmark\benchmark.md
```

First result (13 languages, 231 held-out reviews each): the model trained only on simulated data gets about 0.62 accuracy; a model trained on real reviews gets about 0.86; the keyword baseline is near chance. Assamese and Bodo are detected as Bengali and Hindi by the script-based language detector, because they share those scripts.

## Showing only the Indian (simulated) data

By default the dashboard now serves only the simulated InsightRetail India data, and the Dataset box is hidden. The real Olist (Brazil) data is opt-in:

```powershell
python -m voicesageai.api --db data\current.json --with-real-data
```

## Better language understanding (step 2)

```powershell
pip install indic-transliteration                      # romanised-text experiment
python -m voicesageai.realdata india                   # adds transfer and romanised results to the benchmark
pip install sentence-transformers                      # optional, pulls PyTorch (about 200 MB)
python -m voicesageai.realdata india --transformer     # also benchmarks the multilingual transformer (downloads about 470 MB once)
python -m voicesageai.nlp.aspects "Delivery was fast but the packaging was damaged"
python -m voicesageai.nlp.aspects evaluate
python -m voicesageai.nlp.langid check "यह उत्पाद बहुत अच्छा है"
```

## The transformer is the default text model

Every pipeline run now uses the multilingual transformer, with TF-IDF taking over by itself wherever the transformer is not good enough or cannot run. Nothing needs to be set.

```powershell
pip install sentence-transformers                 # once (pulls PyTorch, about 200 MB)
python -m voicesageai.ops.scheduler --raw data\raw --data data --truth data\ground_truth --force
type data\processed\nlp_report.md
```

Two automatic fallbacks:
* **Per language:** after training, the pipeline holds out 20% of the annotated reviews, scores both models on each language, and sends a language to TF-IDF when TF-IDF is better by at least 2 points, and by at least 3 reviews, on at least 30 rows. Bodo always goes to TF-IDF (the encoder does not cover it).
* **Whole run:** if the transformer cannot load (package missing, no network for the first download, out of memory), the run uses TF-IDF and says so at the top of `nlp_report.md` ("Engine: TF-IDF (automatic fallback)").

The first run downloads the encoder (about 470 MB) and embeds every distinct review once, so it takes minutes, not seconds; later runs reuse the download. The Refresh button behaves the same way. To force the old TF-IDF-only behaviour: `$env:VOICESAGE_NLP_MODEL = "tfidf"` or `--nlp-model tfidf`. The test suite sets this itself so tests never download a model.
