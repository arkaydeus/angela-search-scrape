# Angela Search & Scrape Service

Angela Search & Scrape exposes a FastAPI backend that fans out discovery queries to SearXNG and optional crawl4AI extraction for each result. Use it when you need programmable search, scrape, or a combined workflow behind a single HTTP interface.

## Features
- `/v1/search` wraps SearXNG with configurable engines, language, and categories.
- `/v1/scrape` delegates to crawl4AI for reader-mode page extraction.
- `/v1/search-scrape` chains both operations with bounded concurrency and per-item error capture.
- Structured JSON logs via structlog and settings hydrated from environment variables.

## Local Development
1. Copy `.env.example` to `.env` and fill out the SearXNG and crawl4AI settings.
2. Install dependencies with `uv sync --extra dev` (adds tooling like pytest, ruff).
3. Launch the API using `uv run uvicorn app.main:app --reload`.
4. Run quality gates before pushing changes:
   - `uv run pytest`
   - `uv run ruff check app tests`
   - `uv run ruff format --check app tests`

## Docker Usage
Build and run the container without managing a local Python toolchain:
```bash
docker build -t angela-search-scrape .
docker run --rm -p 8000:8000 --env-file .env angela-search-scrape
```

## Docker Compose
Use `compose.yml` to launch the API alongside local SearXNG and crawl4AI instances.

```bash
docker compose up --build
```

The stack publishes and relies on internal hostnames for service-to-service calls:
- API on http://localhost:8000 (FastAPI docs at http://localhost:8000/docs)
- SearXNG on http://localhost:8080
- crawl4AI on http://localhost:11235

Update `.env` or export variables before running compose if you need alternative endpoints or credentials.
If you customise the SearXNG container, avoid setting a `BASE_URL` that conflicts with the host seen by the FastAPI service; a mismatch triggers 403 responses from SearXNG.
By default `compose.yml` disables SearXNG bot detection, marks the instance as public, and whitelists common Docker subnets via `SEARXNG_SERVER__TRUSTED_PROXY`; tighten those settings before deploying anywhere users can access the service.
The compose file pulls `searxng/searxng:latest` and `unclecode/crawl4ai:latest`; adjust tags if you depend on a specific release.

## Environment Variables
- `APP_SEARXNG_BASE_URL`: SearXNG endpoint (e.g. `http://localhost:8080`).
- `APP_SEARXNG_ENGINES`: Optional comma-separated engine list.
- `APP_SEARXNG_FORWARDED_FOR`: IP value used for `X-Forwarded-For`/`X-Real-IP` when calling SearXNG (defaults to `127.0.0.1`).
- `APP_SEARXNG_FORWARDED_PROTO`: Protocol advertised to SearXNG via `X-Forwarded-Proto` (defaults to `http`).
- `APP_SEARXNG_HOST_HEADER`: Host header (including port) sent to SearXNG (defaults to `searxng:8080`).
- `APP_SEARXNG_USER_AGENT`: User-Agent string used for SearXNG requests (defaults to a desktop Chrome UA).
- `APP_CRAWL4AI_BASE_URL`: crawl4AI base URL (e.g. `http://localhost:11235`).
- `APP_CRAWL4AI_API_KEY`: Optional token for crawl4AI.
- `APP_MAX_SEARCH_RESULTS`: Default result limit when clients omit `limit`.

## Testing & Mocking
Tests live under `tests/` and rely on `respx` to mock external HTTP calls, so suites run offline. Add fixtures in `tests/data/` to model consistent SearXNG payloads when broadening coverage.

## Example Usage
Use `curl` against the local stack once `docker compose up` (or `uvicorn`) is running:

```bash
# Plain search
curl -s \
  -X POST \
  -H 'Content-Type: application/json' \
  http://localhost:8000/v1/search \
  -d '{"query": "fastapi docs", "limit": 3}' | jq

# Scrape a single URL
curl -s \
  -X POST \
  -H 'Content-Type: application/json' \
  http://localhost:8000/v1/scrape \
  -d '{"url": "https://example.org", "reader_mode": true}' | jq

# Search and scrape in one call
curl -s \
  -X POST \
  -H 'Content-Type: application/json' \
  http://localhost:8000/v1/search-scrape \
  -d '{"query": "python web scraping", "limit": 2, "reader_mode": true}' | jq
```

Add `-H "Authorization: Bearer $APP_CRAWL4AI_API_KEY"` headers if your crawl4AI deployment requires authentication.
