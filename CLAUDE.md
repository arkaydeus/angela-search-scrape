# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Angela Search & Scrape API

A FastAPI service that combines SearXNG search with crawl4AI web extraction, providing programmable search and scrape capabilities through a unified HTTP interface.

## Development Commands

```bash
# Install dependencies (including dev tools)
uv sync --extra dev

# Run the API server locally
uv run uvicorn app.main:app --reload

# Run tests
uv run pytest

# Run a single test
uv run pytest tests/test_api.py::test_search_endpoint_returns_results

# Check code quality
uv run ruff check app tests

# Format code
uv run ruff format app tests

# Docker compose stack (includes SearXNG and crawl4AI)
docker compose up --build
```

## Architecture Overview

### Service Architecture
The application follows a layered architecture with clear separation of concerns:

- **API Layer** (`app/api/`): FastAPI endpoints with dependency injection for settings
- **Service Layer** (`app/services/`): Business logic for search, scrape, and combined operations
- **Integration Layer** (`app/integrations/`): External service clients for SearXNG and crawl4AI
- **Models** (`app/models/schemas.py`): Pydantic models for request/response validation

### Key Endpoints
1. `/v1/search` - Wraps SearXNG search with configurable engines and categories
2. `/v1/scrape` - Delegates to crawl4AI for page extraction with reader mode
3. `/v1/search-scrape` - Chains search and scrape with bounded concurrency

### External Dependencies
- **SearXNG**: Meta-search engine accessed via `APP_SEARXNG_BASE_URL`
- **crawl4AI**: Web scraping service accessed via `APP_CRAWL4AI_BASE_URL`

### Concurrency Model
The `/v1/search-scrape` endpoint uses asyncio with semaphore-based concurrency control (default 5, max 10) to prevent overwhelming downstream services. Individual scrape errors are captured per-item rather than failing the entire request.

## Configuration

Settings are managed via environment variables with the `APP_` prefix:
- Copy `.env.example` to `.env` before running locally
- Key settings include service URLs, timeouts, and authentication tokens
- Docker Compose overrides service URLs to use internal hostnames

## Testing Approach

Tests use `respx` for mocking HTTP calls, allowing offline test execution. The test suite includes:
- Unit tests for individual endpoints
- Integration tests for the search-scrape flow
- Mock fixtures in `tests/data/` for consistent SearXNG payloads