PYTHON ?= python
export PYTHONPATH := src

.PHONY: schedule demo users serve dashboard annotate setup generate generate-clean profile pipeline test lint format docs
setup:
	$(PYTHON) -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
generate:          ## realistic raw feed (2% defects) + ground truth
	$(PYTHON) -m voicesageai.generator --out data --seed 42 --scale default --dirty-rate 0.02
generate-clean:    ## perfectly clean feed, for debugging downstream logic
	$(PYTHON) -m voicesageai.generator --out data --seed 42 --scale default --dirty-rate 0
profile:           ## regenerate docs/data_profile.md (measured evidence)
	$(PYTHON) scripts/profile_synthetic_data.py
pipeline:         ## Phases 1b-3: land -> clean -> warehouse -> NLP -> KPIs -> reports (run `make annotate` once first)
	$(PYTHON) -m voicesageai.pipeline --raw data/raw --out data --truth data/ground_truth

annotate:         ## Phase 3: simulate the human annotation sample used to train the NLP models
	$(PYTHON) -m voicesageai.nlp.annotate --truth data/ground_truth --out data/annotations --n 4000 --noise 0.04
test:
	$(PYTHON) -m pytest -q
lint:
	ruff check src tests scripts
format:
	ruff format src tests scripts
docs:
	$(PYTHON) scripts/render_schema_docs.py
	$(PYTHON) scripts/render_warehouse_docs.py

serve:            ## Phase 5: API + dashboard on http://127.0.0.1:8000 (close anything else using the warehouse)
	$(PYTHON) -m voicesageai.api --db data/warehouse.duckdb

dashboard:        ## Phase 5: rebuild the React dashboard (needs Node 18+); output goes to dashboard/dist
	cd dashboard && npm install && npm run build

schedule:         ## Phase 6: one guarded run (retries, monitoring gate, atomic publish)
	$(PYTHON) -m voicesageai.ops.scheduler --raw data/raw --data data --truth data/ground_truth --annotations data/annotations/annotations.csv

demo:             ## Phase 6: generate -> annotate -> run -> publish -> make keys, in one command
	$(PYTHON) -m voicesageai.ops.demo --scale small

users:            ## Phase 6: list dashboard users (create: python -m voicesageai.ops.users create --username X --role viewer)
	$(PYTHON) -m voicesageai.ops.users list
