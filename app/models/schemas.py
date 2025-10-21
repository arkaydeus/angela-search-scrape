"""Shared API schema definitions."""

from typing import Any

from pydantic import AnyHttpUrl, BaseModel, Field


class SearchRequest(BaseModel):
    """Request body for performing a search via SearXNG.

    This endpoint wraps SearXNG's meta-search capabilities, allowing you to
    search across multiple search engines simultaneously.

    Example request body:
        {
            "query": "python asyncio tutorial",
            "limit": 10,
            "engines": "google,duckduckgo",
            "language": "en",
            "categories": "general"
        }

    Minimal request:
        {
            "query": "your search query"
        }
    """

    query: str = Field(
        ...,
        min_length=1,
        max_length=512,
        description="Search query string (required)",
        examples=["python asyncio tutorial", "FastAPI documentation"],
    )
    limit: int | None = Field(
        None,
        ge=1,
        le=20,
        description="Maximum number of results to return (default: 5)",
        examples=[10],
    )
    engines: str | None = Field(
        None,
        description=(
            "Comma-separated list of search engines to query. "
            "Examples: 'google,duckduckgo', 'bing,qwant'. "
            "Leave empty to use default engines."
        ),
        examples=["google,duckduckgo", "bing"],
    )
    language: str | None = Field(
        None,
        description=(
            "Language code for search results (e.g., 'en', 'es', 'fr'). "
            "Defaults to 'en' if not specified."
        ),
        examples=["en", "es"],
    )
    categories: str | None = Field(
        None,
        description=(
            "Comma-separated list of SearXNG categories. "
            "Examples: 'general', 'images', 'videos', 'news', 'science'. "
            "Leave empty for general search."
        ),
        examples=["general", "science,news"],
    )


class SearchResult(BaseModel):
    title: str
    url: AnyHttpUrl
    snippet: str | None = None
    engine: str | None = None
    score: float | None = None


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResult]
    elapsed_ms: float


class ScrapeRequest(BaseModel):
    """Request body for scraping a single web page.

    Uses crawl4AI to extract clean, readable content from any web page.
    Reader mode removes ads, navigation, and other clutter.

    Example request body:
        {
            "url": "https://docs.python.org/3/tutorial/",
            "reader_mode": true,
            "headers": {
                "User-Agent": "Custom Bot/1.0"
            }
        }

    Minimal request:
        {
            "url": "https://docs.python.org/3/tutorial/"
        }
    """

    url: AnyHttpUrl = Field(
        ...,
        description="URL of the page to scrape (required)",
        examples=["https://docs.python.org/3/tutorial/", "https://realpython.com/"],
    )
    reader_mode: bool = Field(
        True,
        description=(
            "Enable reader mode for clean content extraction. "
            "Removes navigation, ads, and formatting. Recommended for articles."
        ),
    )
    headers: dict[str, str] | None = Field(
        None,
        description=(
            "Custom HTTP headers to send with the request. "
            "Useful for authentication or custom user agents."
        ),
        examples=[{"User-Agent": "MyBot/1.0", "Authorization": "Bearer token"}],
    )


class ScrapeResponse(BaseModel):
    url: AnyHttpUrl
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    elapsed_ms: float


class SearchScrapeRequest(SearchRequest):
    """Request body for combined search and scrape operation.

    Performs a search and automatically scrapes all result pages concurrently.
    Inherits all SearchRequest fields plus scraping options.

    Example request body:
        {
            "query": "FastAPI best practices",
            "limit": 5,
            "reader_mode": true,
            "scrape_concurrency": 3,
            "engines": "google,duckduckgo"
        }

    Minimal request:
        {
            "query": "your search query"
        }
    """

    reader_mode: bool = Field(
        True,
        description=(
            "Enable reader mode for scraped content. "
            "Removes ads and clutter from all scraped pages."
        ),
    )
    scrape_concurrency: int = Field(
        5,
        ge=1,
        le=10,
        description=(
            "Number of pages to scrape simultaneously (1-10). "
            "Higher values are faster but use more resources."
        ),
        examples=[3, 5],
    )


class SearchScrapeItem(BaseModel):
    search: SearchResult
    scrape: ScrapeResponse | None = None
    error: str | None = None


class SearchScrapeResponse(BaseModel):
    query: str
    items: list[SearchScrapeItem]
    elapsed_ms: float


class ErrorResponse(BaseModel):
    detail: str


class DeepCrawlRequest(BaseModel):
    """Request body for deep crawling a website.

    Recursively crawls a website by following links, extracting content from
    each page. Supports filtering, categorization, and multiple crawl strategies.

    Example request body (documentation crawl):
        {
            "url": "https://docs.python.org/3/",
            "max_depth": 3,
            "max_pages": 50,
            "filter_preset": "documentation",
            "categorize_results": true,
            "parse_sitemap": true
        }

    Example request body (focused blog crawl):
        {
            "url": "https://realpython.com/",
            "max_depth": 2,
            "max_pages": 20,
            "url_pattern": "/blog/",
            "keywords": ["tutorial", "guide"],
            "strategy": "best"
        }

    Minimal request:
        {
            "url": "https://docs.python.org/3/"
        }
    """

    url: AnyHttpUrl = Field(
        ...,
        description="Starting URL for the crawl (required)",
        examples=["https://docs.python.org/3/", "https://realpython.com/"],
    )
    max_depth: int = Field(
        2,
        ge=1,
        le=5,
        description=(
            "Maximum link depth to follow (1-5). "
            "Depth 1 = starting page only, 2 = one level of links, etc."
        ),
        examples=[2, 3],
    )
    max_pages: int = Field(
        10,
        ge=1,
        le=100,
        description="Maximum total pages to crawl (1-100)",
        examples=[10, 50],
    )
    include_external: bool = Field(
        False,
        description=(
            "Follow links to external domains. "
            "False = stay on same domain (recommended)."
        ),
    )
    include_subdomains: bool = Field(
        True,
        description=(
            "Follow links to subdomains (e.g., blog.example.com from example.com). "
            "Only applies when include_external is false."
        ),
    )
    reader_mode: bool = Field(
        True,
        description=(
            "Use reader mode for clean content extraction. "
            "Removes navigation, ads, and clutter."
        ),
    )
    strategy: str = Field(
        "bfs",
        description=(
            "Crawl strategy:\n"
            "- 'bfs' (breadth-first): Crawl all pages at depth 1, then depth 2, etc.\n"
            "- 'dfs' (depth-first): Follow each link chain to max depth before backtracking\n"  # noqa: E501
            "- 'best' (relevance): Prioritize pages by keyword relevance (requires keywords)"  # noqa: E501
        ),
        examples=["bfs", "dfs", "best"],
    )
    url_pattern: str | None = Field(
        None,
        description=(
            "Regex pattern to filter URLs. Only URLs matching this pattern are crawled. "  # noqa: E501
            "Example: '/docs/' to only crawl documentation pages."
        ),
        examples=["/docs/", "/blog/\\d{4}/"],
    )
    keywords: list[str] | None = Field(
        None,
        description=(
            "Keywords for relevance scoring. Pages are scored based on keyword frequency. "  # noqa: E501
            "Required when using 'best' strategy."
        ),
        examples=[["tutorial", "guide"], ["API", "endpoint"]],
    )
    headers: dict[str, str] | None = Field(
        None,
        description="Custom HTTP headers for all requests during the crawl",
        examples=[{"User-Agent": "MyBot/1.0"}],
    )
    scrape_concurrency: int = Field(
        3,
        ge=1,
        le=10,
        description=(
            "Number of pages to scrape simultaneously (1-10). "
            "Higher = faster but more resource intensive."
        ),
        examples=[3, 5],
    )
    filter_preset: str | None = Field(
        None,
        description=(
            "Pre-built filter configurations:\n"
            "- 'documentation': Target docs, guides, tutorials, API references\n"
            "- 'blog': Target blog posts, articles, news\n"
            "- 'api-docs': Target API documentation and endpoint specs\n"
            "- 'technical': Target technical specs, architecture docs, RFCs"
        ),
        examples=["documentation", "blog"],
    )
    content_filters: list[str] | None = Field(
        None,
        description=(
            "Text patterns that must appear in page content. "
            "Only pages containing these patterns are included. "
            "Case-insensitive matching."
        ),
        examples=[["Getting Started", "Installation"], ["Published", "Author"]],
    )
    parse_sitemap: bool = Field(
        False,
        description=(
            "Parse sitemap.xml to discover URLs before crawling. "
            "Significantly speeds up discovery of all site pages."
        ),
    )
    smart_url_analysis: bool = Field(
        False,
        description=(
            "Automatically detect documentation patterns in URLs. "
            "Identifies docs, examples, changelogs, etc."
        ),
    )
    categorize_results: bool = Field(
        False,
        description=(
            "Categorize each page by type (docs, blog, api, tutorial). "
            "Includes category counts in the response."
        ),
    )


class CrawledPage(BaseModel):
    url: AnyHttpUrl
    content: str
    depth: int
    title: str | None = None
    relevance_score: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    category: str | None = Field(
        None, description="Page category: docs, blog, api, tutorial, etc."
    )


class DeepCrawlResponse(BaseModel):
    starting_url: AnyHttpUrl
    pages_crawled: int
    max_depth_reached: int
    pages: list[CrawledPage]
    elapsed_ms: float
    categories: dict[str, int] | None = Field(
        None, description="Count of pages by category"
    )
