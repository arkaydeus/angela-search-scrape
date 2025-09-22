# syntax=docker/dockerfile:1

FROM python:3.12-slim AS base

ENV UV_CACHE_DIR=/root/.cache/uv \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

RUN pip install --no-cache-dir uv

WORKDIR /app

COPY . .

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

RUN if [[ -f uv.lock ]]; then \
      uv sync --frozen --no-dev; \
    else \
      uv sync --no-dev; \
    fi

EXPOSE 8000

CMD ["uv", "run", "--no-dev", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
