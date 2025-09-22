# Repository Guidelines

This repository implements a Python FastAPI service that orchestrates SearXNG search results and crawl4AI page extraction. Treat `docs/prd.md` as the single source of product requirements while you build out the service surface area.

## Project Structure & Module Organization
Place the FastAPI entrypoint in `app/main.py` with routers grouped under `app/api/`. Encapsulate search aggregation logic in `app/services/search.py` and crawler orchestration in `app/services/crawl.py`. Consolidate external API adapters inside `app/integrations/` (e.g., `searxng.py`, `crawl4ai.py`). Keep shared schemas in `app/models/` and persistence or cache helpers under `app/storage/`. Store automated tests in `tests/` mirroring the module tree, and keep additional specifications or sequence diagrams alongside `docs/prd.md`.

## Build, Test, and Development Commands
Use `uv` for environment management and dependency resolution. Run `uv sync` to install or update the lockfile-defined toolchain (ensure `pyproject.toml` and `uv.lock` stay committed). Start the API locally with `uv run uvicorn app.main:app --reload`. Execute unit and integration suites via `uv run pytest`. Enforce linting via `uv run ruff check app tests` and formatting via `uv run ruff format --check app tests`. When adding packages, prefer `uv add <package>` so the lockfile remains authoritative. Local stacks can be launched with `docker compose up --build` to spin up SearXNG, crawl4AI, and the FastAPI service together. Tune `APP_SEARXNG_FORWARDED_FOR`, `APP_SEARXNG_FORWARDED_PROTO`, `APP_SEARXNG_HOST_HEADER`, and `APP_SEARXNG_USER_AGENT` if your SearXNG deployment enforces proxy or bot-detection headers (the default UA mimics desktop Chrome).

The development `compose.yml` disables SearXNG bot detection, marks the instance public, and trusts the local Docker subnets—remove or tighten these options (`SEARXNG_BOTDETECTION__ENABLED=false`, `SEARXNG_SERVER__PUBLIC_INSTANCE=true`, and `SEARXNG_SERVER__TRUSTED_PROXY`) before shipping to shared environments.

## Coding Style & Naming Conventions
Follow PEP 8 with Ruff's formatter (88-character line width). Name modules and packages with lowercase underscores. Export FastAPI routers as `router` to keep imports uniform. Favor Pydantic models for request/response schemas and suffix them with `Schema`. Keep async function names action-oriented (`fetch_results`, `combine_snippets`).

## Testing Guidelines
Target `pytest` for all test suites and keep async behavior covered with `pytest-asyncio`. Mock SearXNG and crawl4AI HTTP calls via `respx` or `httpx.MockTransport` to avoid hitting live endpoints. Include regression fixtures that capture representative SearXNG payloads in `tests/data/`. Gate merges on CI runs covering unit, integration, and schema validation layers.

## Commit & Pull Request Guidelines
Use Conventional Commits such as `feat(search): add searxng adapter` or `fix(api): debounce crawl timeouts`. Pull requests should enumerate affected modules, document new environment variables, and paste snippets from critical commands (tests, formatters, `uv run uvicorn` smoke test). Reference the relevant section in `docs/prd.md` so reviewers can map changes back to the product goals.

## Security & Configuration Tips
Load SearXNG endpoints, API keys, and crawl4AI credentials from `.env` files and surface them through `pydantic-settings`. Never log raw tokens; mask sensitive values before emitting structured logs. When storing extracted page content, enforce size limits and redact personal data before persisting or returning it to clients.
