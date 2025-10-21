# Angela Search & Scrape Service

Angela Search & Scrape exposes a FastAPI backend that fans out discovery queries to SearXNG and optional crawl4AI extraction for each result. Use it when you need programmable search, scrape, or a combined workflow behind a single HTTP interface.

## Features
- `/v1/search` wraps SearXNG with configurable engines, language, and categories.
- `/v1/scrape` delegates to crawl4AI for reader-mode page extraction.
- `/v1/deep-crawl` performs recursive website crawling up to specified depth with multiple strategies.
- `/v1/search-scrape` chains search and scrape operations with bounded concurrency and per-item error capture.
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

## API Endpoints

### 1. Search Endpoint - `/v1/search`
Performs a web search using SearXNG and returns structured results.

**Request Body:**
```json
{
  "query": "search terms",      // Required: Search query string
  "limit": 10,                  // Optional: Number of results (1-20, default: from APP_MAX_SEARCH_RESULTS)
  "engines": "google,bing",     // Optional: Comma-separated engine list (default: all available)
  "language": "en",              // Optional: Language code (default: from APP_SEARXNG_LANGUAGE)
  "categories": "general,news"   // Optional: Comma-separated categories to search
}
```

**Response:**
```json
{
  "query": "search terms",
  "results": [
    {
      "title": "Result Title",
      "url": "https://example.com",
      "snippet": "Brief description of the result...",
      "engine": "google",
      "score": 1.5
    }
  ],
  "elapsed_ms": 500.25
}
```

### 2. Scrape Endpoint - `/v1/scrape`
Extracts content from a single URL using crawl4AI.

**Request Body:**
```json
{
  "url": "https://docs.python.org/3/tutorial/",  // Required: URL to scrape
  "reader_mode": true,                           // Optional: Extract main content only (default: true)
  "headers": {                                   // Optional: Custom HTTP headers for the request
    "User-Agent": "Custom UA"
  }
}
```

**Response:**
```json
{
  "url": "https://docs.python.org/3/tutorial/",
  "content": "Extracted markdown content...",
  "metadata": {
    "title": "Page Title",
    "description": "Page description",
    // Additional metadata from crawl4AI
  },
  "elapsed_ms": 1200.50
}
```

### 3. Deep Crawl Endpoint - `/v1/deep-crawl`
Performs recursive crawling of a website, following links up to a specified depth with advanced filtering and categorization options.

**Request Body:**
```json
{
  "url": "https://docs.python.org/3/",    // Required: Starting URL to crawl
  "max_depth": 2,                         // Optional: Maximum depth to crawl (1-5, default: 2)
  "max_pages": 10,                        // Optional: Maximum pages to crawl (1-100, default: 10)
  "include_external": false,              // Optional: Follow external domain links (default: false)
  "include_subdomains": true,             // Optional: Include subdomains of starting domain (default: true)
  "reader_mode": true,                    // Optional: Use reader mode extraction (default: true)
  "strategy": "bfs",                      // Optional: Crawl strategy - "bfs", "dfs", or "best" (default: "bfs")
  "url_pattern": ".*tutorial.*",          // Optional: Regex pattern to filter URLs
  "keywords": ["python", "guide"],        // Optional: Keywords for relevance scoring
  "scrape_concurrency": 3,                // Optional: Concurrent scrape requests (1-10, default: 3)
  "headers": {                            // Optional: Custom HTTP headers
    "User-Agent": "Custom UA"
  },
  // Advanced filtering options (all optional, default: off)
  "filter_preset": "documentation",        // Pre-built filter: "documentation", "blog", "api-docs", "technical"
  "content_filters": ["Installation"],     // Content must contain these patterns
  "parse_sitemap": false,                  // Parse sitemap.xml to discover URLs
  "smart_url_analysis": false,             // Auto-detect and prioritize doc patterns
  "categorize_results": false              // Categorize pages by type
}
```

**Response:**
```json
{
  "starting_url": "https://docs.python.org/3/",
  "pages_crawled": 8,
  "max_depth_reached": 2,
  "pages": [
    {
      "url": "https://docs.python.org/3/",
      "content": "Markdown content of the page...",
      "depth": 0,
      "title": "Python Documentation",
      "relevance_score": 0.95,
      "category": "docs",  // Only included if categorize_results is true
      "metadata": {
        "description": "Page description",
        // Additional metadata
      },
      "error": null
    },
    {
      "url": "https://docs.python.org/3/tutorial/",
      "content": "Tutorial content...",
      "depth": 1,
      "title": "Python Tutorial",
      "relevance_score": 0.87,
      "category": "tutorial",
      "metadata": {...},
      "error": null
    }
  ],
  "categories": {  // Only included if categorize_results is true
    "docs": 3,
    "tutorial": 4,
    "api": 1
  },
  "elapsed_ms": 5500.25
}
```

**Crawl Strategies:**
- `bfs` - Breadth-First Search: Explores all pages at current depth before going deeper
- `dfs` - Depth-First Search: Follows links deeply before exploring siblings
- `best` - Best-First: Prioritizes most relevant pages based on keywords and scoring

**Filter Presets:**
- `documentation` - Finds docs, guides, tutorials, API references
- `blog` - Finds blog posts, articles, news, updates
- `api-docs` - Finds API documentation, endpoints, OpenAPI/Swagger docs
- `technical` - Finds technical docs, architecture, specs, whitepapers

### 4. Search & Scrape Endpoint - `/v1/search-scrape`
Performs a search and then scrapes content from each result concurrently.

**Request Body:**
```json
{
  "query": "search terms",        // Required: Search query string
  "limit": 5,                     // Optional: Number of results to search and scrape
  "engines": "google,bing",       // Optional: Search engines to use
  "language": "en",                // Optional: Search language
  "categories": "general",         // Optional: Search categories
  "reader_mode": true,             // Optional: Use reader mode for scraping (default: true)
  "scrape_concurrency": 5          // Optional: Concurrent scrape requests (1-10, default: 5)
}
```

**Response:**
```json
{
  "query": "search terms",
  "items": [
    {
      "search": {
        "title": "Result Title",
        "url": "https://example.com",
        "snippet": "Description...",
        "engine": "google",
        "score": 1.5
      },
      "scrape": {
        "url": "https://example.com",
        "content": "Full markdown content...",
        "metadata": {...},
        "elapsed_ms": 800.25
      },
      "error": null  // Will contain error message if scraping failed
    }
  ],
  "elapsed_ms": 2500.75
}
```

### Available Search Engines
Common engines include: `google`, `bing`, `duckduckgo`, `brave`, `startpage`, `qwant`, `yahoo`, `wikipedia`

### Available Categories
- `general` - General web search
- `images` - Image search
- `videos` - Video search
- `news` - News articles
- `map` - Maps and locations
- `music` - Music content
- `it` - IT and technology
- `science` - Scientific content
- `files` - File downloads
- `social media` - Social media posts

### Language Codes
Common codes: `en` (English), `es` (Spanish), `fr` (French), `de` (German), `it` (Italian), `pt` (Portuguese), `ru` (Russian), `zh` (Chinese), `ja` (Japanese), `ko` (Korean)

## Example Usage
```bash
# Search for Python tutorials
curl -s -X POST http://localhost:8000/v1/search \
  -H 'Content-Type: application/json' \
  -d '{
    "query": "python tutorials",
    "limit": 5,
    "engines": "google,duckduckgo",
    "language": "en"
  }' | jq

# Scrape a webpage with custom headers
curl -s -X POST http://localhost:8000/v1/scrape \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://docs.python.org/3/tutorial/",
    "reader_mode": true,
    "headers": {
      "Accept-Language": "en-US"
    }
  }' | jq

# Search and scrape news articles
curl -s -X POST http://localhost:8000/v1/search-scrape \
  -H 'Content-Type: application/json' \
  -d '{
    "query": "artificial intelligence",
    "limit": 3,
    "categories": "news",
    "reader_mode": true,
    "scrape_concurrency": 3
  }' | jq

# Deep crawl a website
curl -s -X POST http://localhost:8000/v1/deep-crawl \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://docs.python.org/3/",
    "max_depth": 3,
    "max_pages": 20,
    "strategy": "bfs",
    "url_pattern": ".*tutorial.*",
    "keywords": ["python", "guide"],
    "reader_mode": true
  }' | jq
```

Add `-H "Authorization: Bearer $APP_CRAWL4AI_API_KEY"` headers if your crawl4AI deployment requires authentication.

## Deep Crawl Advanced Examples

### Finding Documentation
Use the `documentation` preset to automatically find docs, guides, and tutorials:

```bash
curl -s -X POST http://localhost:8000/v1/deep-crawl \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://docs.python.org/3/",
    "filter_preset": "documentation",
    "max_depth": 3,
    "max_pages": 50,
    "include_subdomains": true,
    "categorize_results": true
  }' | jq
```

### Finding Blog Posts
Use the `blog` preset to discover blog posts and articles:

```bash
curl -s -X POST http://localhost:8000/v1/deep-crawl \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://realpython.com",
    "filter_preset": "blog",
    "max_depth": 2,
    "max_pages": 30,
    "include_subdomains": true,
    "smart_url_analysis": true
  }' | jq
```

### Finding API Documentation
Use the `api-docs` preset to find API references and endpoints:

```bash
curl -s -X POST http://localhost:8000/v1/deep-crawl \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://fastapi.tiangolo.com",
    "filter_preset": "api-docs",
    "content_filters": ["Authentication", "Endpoint"],
    "max_pages": 40,
    "categorize_results": true
  }' | jq
```

### Using Content Filters
Find pages containing specific content patterns:

```bash
curl -s -X POST http://localhost:8000/v1/deep-crawl \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://docs.python.org/3/",
    "content_filters": [
      "Getting Started",
      "Installation",
      "Quick Start",
      "Tutorial"
    ],
    "max_depth": 3,
    "max_pages": 25
  }' | jq
```

### Parsing Sitemaps
Discover all pages from sitemap.xml:

```bash
curl -s -X POST http://localhost:8000/v1/deep-crawl \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://docs.python.org/3/",
    "parse_sitemap": true,
    "url_pattern": "(tutorial|howto|library)",
    "max_pages": 100,
    "categorize_results": true
  }' | jq
```

### Combining Multiple Filters
Use multiple filtering strategies together:

```bash
curl -s -X POST http://localhost:8000/v1/deep-crawl \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://realpython.com",
    "filter_preset": "technical",
    "content_filters": ["Python", "Tutorial"],
    "keywords": ["async", "fastapi", "web"],
    "strategy": "best",
    "parse_sitemap": true,
    "smart_url_analysis": true,
    "categorize_results": true,
    "max_depth": 3,
    "max_pages": 50
  }' | jq
```

### Analyzing Results by Category
When using `categorize_results`, you can analyze the distribution:

```bash
# Get category distribution
curl -s -X POST http://localhost:8000/v1/deep-crawl \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://docs.python.org/3/",
    "max_pages": 50,
    "categorize_results": true,
    "smart_url_analysis": true
  }' | jq '.categories'

# Filter to only documentation pages
curl -s -X POST http://localhost:8000/v1/deep-crawl \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://docs.python.org/3/",
    "max_pages": 50,
    "categorize_results": true
  }' | jq '.pages[] | select(.category == "docs")'
```

### Subdomain Handling
Control whether to include subdomains:

```bash
# Include all subdomains (default)
curl -s -X POST http://localhost:8000/v1/deep-crawl \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://www.example.com",
    "include_subdomains": true,
    "max_pages": 30
  }' | jq

# Exclude subdomains (stay on exact domain)
curl -s -X POST http://localhost:8000/v1/deep-crawl \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://www.example.com",
    "include_subdomains": false,
    "max_pages": 30
  }' | jq
```
