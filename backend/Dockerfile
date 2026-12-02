FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml README.md ./
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./
RUN python -m pip install --no-cache-dir "pip==26.2.1" "setuptools==84.1.0" \
    && python -m pip install --no-cache-dir . \
    && python -m app.data.prepare_semantic --download --model-dir /opt/cravewise-semantic \
    && python -m app.data.prepare_source_aware --download --model-dir /opt/cravewise-source \
    && groupadd --system cravewise \
    && useradd --system --gid cravewise --no-create-home cravewise

# An approved precomputed index is required to include the optional encoder.
ARG CULINARY_HYBRID_INDEX_SHA256=""
RUN if [ -n "$CULINARY_HYBRID_INDEX_SHA256" ]; then \
      python -m app.data.prepare_culinary_hybrid --download \
        --model-dir /opt/cravewise-hybrid --output /app/app/data/culinary_hybrid_index.json.gz \
        --check-index "$CULINARY_HYBRID_INDEX_SHA256"; \
    fi

ENV SEMANTIC_MODEL_DIR=/opt/cravewise-semantic \
    EXPERIMENTAL_SEARCH_MODEL_DIR=/opt/cravewise-source \
    CULINARY_HYBRID_MODEL_DIR=/opt/cravewise-hybrid \
    CULINARY_HYBRID_INDEX_SHA256=$CULINARY_HYBRID_INDEX_SHA256

EXPOSE 8000
USER cravewise
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-proxy-headers --timeout-keep-alive 5"]
