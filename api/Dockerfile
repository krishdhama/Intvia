# Intvia API on Render free web service (TDD §12). Build from the repo root:
#   docker build -f api/Dockerfile -t intvia-api .
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

WORKDIR /app
# Dependencies first, for layer caching.
COPY pyproject.toml uv.lock ./
COPY engine/pyproject.toml engine/pyproject.toml
COPY api/pyproject.toml api/pyproject.toml
RUN mkdir -p engine/intvia && touch engine/intvia/__init__.py \
    && uv sync --locked --no-dev --no-install-workspace

# Code, config and the pre-voiced clips (never written at runtime).
COPY engine/intvia engine/intvia
COPY engine/assets engine/assets
COPY api api
RUN uv sync --locked --no-dev

# Render sets PORT (default 10000).
CMD ["sh", "-c", "uv run --no-sync uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-10000}"]
