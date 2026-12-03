# VoiceSageAI: API + dashboard + scheduler in one image. NOT built or run in the authoring environment (no Docker there);
# see docs/runbook.md section 9 for what was and was not verified.
#
# Stage 1 builds the dashboard, so the image does not depend on a dist folder copied from your PC.
FROM node:20-slim AS dashboard
WORKDIR /d
COPY dashboard/package.json dashboard/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY dashboard/index.html dashboard/vite.config.js ./
COPY dashboard/src ./src
RUN npx vite build

# Stage 2 is the application.
FROM python:3.11-slim

# TRANSFORMER=1 adds the multilingual transformer (PyTorch, about 2 GB). Without it the pipeline uses the TF-IDF model, which is
# also what it falls back to on its own when the transformer cannot load.
ARG TRANSFORMER=0
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PYTHONPATH=/app/src
WORKDIR /app

COPY requirements.txt ./
RUN if [ "$TRANSFORMER" = "1" ]; then pip install -r requirements.txt; \
    else grep -v -e sentence-transformers -e indic-transliteration requirements.txt > /tmp/req.txt && pip install -r /tmp/req.txt; fi

COPY pyproject.toml ./
COPY src ./src
COPY contracts ./contracts
COPY warehouse ./warehouse
COPY scripts ./scripts
COPY --from=dashboard /d/dist ./dashboard/dist

RUN useradd --create-home --uid 10001 voicesage && mkdir -p /app/data && chown -R voicesage /app
USER voicesage

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health',timeout=4).status==200 else 1)"

# Listens on 0.0.0.0, which the launcher only allows when a users or key file exists (data/users.json).
CMD ["python", "-m", "voicesageai.api", "--db", "data/current.json", "--users", "data/users.json", "--host", "0.0.0.0", "--port", "8000"]
