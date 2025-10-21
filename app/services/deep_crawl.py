"""Business logic for deep crawl operations."""

from __future__ import annotations

import asyncio
import re
from collections import deque
from time import perf_counter
from urllib.parse import urljoin, urlparse

import httpx
import structlog

from app.config import AppSettings
from app.integrations.crawl4ai import perform_crawl
from app.models.schemas import CrawledPage, DeepCrawlRequest, DeepCrawlResponse
from app.services.errors import CrawlServiceError

logger = structlog.get_logger(__name__)


# Preset filter configurations
PRESET_FILTERS = {
    "documentation": {
        "url_patterns": [
            r"(docs?|documentation|guide|tutorial|manual|reference|api)",
            r"/(docs?|documentation|guide|tutorial|manual|reference|api)/",
        ],
        "content_patterns": [
            "Getting Started",
            "Installation",
            "Quick Start",
            "API Reference",
            "Configuration",
            "Examples",
            "Usage",
        ],
    },
    "blog": {
        "url_patterns": [
            r"(blog|post|article|news|stories)",
            r"/(blog|post|article|news|stories)/",
            r"/\d{4}/\d{2}/",  # Date patterns
        ],
        "content_patterns": [
            "Published",
            "Author",
            "Read more",
            "Comments",
            "Share this",
            "Related posts",
        ],
    },
    "api-docs": {
        "url_patterns": [
            r"(api|endpoints?|methods?|swagger|openapi|graphql)",
            r"/(api|endpoints?|methods?|swagger|openapi|graphql)/",
        ],
        "content_patterns": [
            "Endpoint",
            "Request",
            "Response",
            "Parameters",
            "Authentication",
            "Status Codes",
            "Rate Limits",
        ],
    },
    "technical": {
        "url_patterns": [
            r"(technical|architecture|design|spec|rfc|whitepaper)",
            r"/(technical|architecture|design|spec|rfc|whitepaper)/",
        ],
        "content_patterns": [
            "Architecture",
            "Design",
            "Implementation",
            "Specification",
            "Technical",
        ],
    },
}


def categorize_url(url: str, smart_analysis: bool = False) -> str | None:
    """Categorize a URL based on patterns."""
    url_lower = url.lower()

    # Check documentation patterns
    doc_patterns = [
        r"/docs?/", r"/documentation/", r"/guide/", r"/tutorial/",
        r"/manual/", r"/reference/", r"/api/", r"/faq/", r"/help/"
    ]
    if any(re.search(p, url_lower) for p in doc_patterns):
        return "docs"

    # Check blog patterns
    blog_patterns = [
        r"/blog/", r"/posts?/", r"/articles?/", r"/news/",
        r"/\d{4}/\d{2}/", r"/stories/", r"/updates/"
    ]
    if any(re.search(p, url_lower) for p in blog_patterns):
        return "blog"

    # Check API documentation patterns
    api_patterns = [r"/api/", r"/swagger", r"/openapi", r"/graphql", r"/rest/"]
    if any(re.search(p, url_lower) for p in api_patterns):
        return "api"

    # Check tutorial patterns
    tutorial_patterns = [
        r"/tutorial/", r"/how-to/", r"/getting-started/", r"/quickstart/"
    ]
    if any(re.search(p, url_lower) for p in tutorial_patterns):
        return "tutorial"

    if smart_analysis:
        # Additional smart analysis
        if "example" in url_lower or "sample" in url_lower:
            return "examples"
        if "changelog" in url_lower or "release" in url_lower:
            return "releases"
        if "about" in url_lower or "team" in url_lower or "contact" in url_lower:
            return "about"

    return None


def categorize_content(content: str, title: str | None = None) -> str | None:
    """Categorize content based on text patterns."""
    content_lower = content.lower()
    title_lower = (title or "").lower()

    # Documentation indicators
    doc_indicators = [
        "getting started", "installation", "configuration",
        "quick start", "prerequisites", "setup guide"
    ]
    doc_count = sum(
        1 for ind in doc_indicators
        if ind in content_lower or ind in title_lower
    )

    # Blog indicators
    blog_indicators = [
        "published", "author:", "by ", "comments", "share this",
        "read more", "continue reading", "related posts"
    ]
    blog_count = sum(1 for ind in blog_indicators if ind in content_lower)

    # API indicators
    api_indicators = [
        "endpoint", "request body", "response", "status code",
        "authentication", "api key", "bearer token", "rate limit"
    ]
    api_count = sum(1 for ind in api_indicators if ind in content_lower)

    # Tutorial indicators
    tutorial_indicators = [
        "step 1", "step 2", "first,", "next,", "finally,",
        "how to", "tutorial", "walkthrough"
    ]
    tutorial_count = sum(
        1 for ind in tutorial_indicators
        if ind in content_lower or ind in title_lower
    )

    # Determine category based on highest count
    scores = {
        "docs": doc_count,
        "blog": blog_count,
        "api": api_count,
        "tutorial": tutorial_count,
    }

    max_score = max(scores.values())
    if max_score >= 2:
        return max(scores, key=lambda k: scores[k])

    return None


def extract_links(content: str, base_url: str) -> set[str]:
    """Extract all links from HTML/Markdown content."""
    links = set()

    # Extract href links
    href_pattern = r'href=["\']([^"\'\ >]+)["\']'
    for match in re.finditer(href_pattern, content, re.IGNORECASE):
        url = match.group(1)
        if not url.startswith(("#", "mailto:", "tel:", "javascript:")):
            absolute_url = urljoin(base_url, url)
            links.add(absolute_url)

    # Extract markdown links
    md_pattern = r'\[([^\]]+)\]\(([^\)]+)\)'
    for match in re.finditer(md_pattern, content):
        url = match.group(2)
        if not url.startswith(("#", "mailto:", "tel:", "javascript:")):
            absolute_url = urljoin(base_url, url)
            links.add(absolute_url)

    return links


async def parse_sitemap(url: str) -> set[str]:
    """Parse sitemap.xml to discover URLs."""
    sitemap_urls = set()

    # Try common sitemap locations
    base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    sitemap_locations = [
        f"{base_url}/sitemap.xml",
        f"{base_url}/sitemap_index.xml",
        f"{base_url}/sitemap-index.xml",
    ]

    async with httpx.AsyncClient(timeout=10) as client:
        for sitemap_url in sitemap_locations:
            try:
                response = await client.get(sitemap_url)
                if response.status_code == 200:
                    content = response.text
                    # Extract URLs from sitemap
                    url_pattern = r'<loc>([^<]+)</loc>'
                    for match in re.finditer(url_pattern, content):
                        sitemap_urls.add(match.group(1))

                    # Check for sitemap index
                    if 'sitemapindex' in content:
                        # Extract nested sitemaps
                        nested_pattern = r'<loc>([^<]+\.xml)</loc>'
                        for match in re.finditer(nested_pattern, content):
                            nested_url = match.group(1)
                            try:
                                nested_response = await client.get(nested_url)
                                if nested_response.status_code == 200:
                                    nested_content = nested_response.text
                                    for url_match in re.finditer(
                                        url_pattern, nested_content
                                    ):
                                        sitemap_urls.add(url_match.group(1))
                            except Exception:
                                continue

                    if sitemap_urls:
                        logger.info(
                            "sitemap.parsed",
                            sitemap_url=sitemap_url,
                            urls_found=len(sitemap_urls),
                        )
                        break
            except Exception as exc:
                logger.debug("sitemap.fetch_failed", url=sitemap_url, error=str(exc))
                continue

    return sitemap_urls


def get_root_domain(domain: str) -> str:
    """Extract root domain from a full domain.

    Example: 'example.com' from 'sub.example.com'
    """
    parts = domain.split('.')
    if len(parts) >= 2:
        # Handle common TLDs with two parts (e.g., .co.uk)
        two_part_tlds = ('co', 'ac', 'gov', 'org', 'net', 'edu')
        if len(parts) >= 3 and parts[-2] in two_part_tlds:
            return '.'.join(parts[-3:])
        return '.'.join(parts[-2:])
    return domain


def should_crawl_url(
    url: str,
    base_domain: str,
    include_external: bool,
    include_subdomains: bool,
    url_pattern: str | None,
) -> bool:
    """Check if a URL should be crawled based on filters."""
    parsed = urlparse(url)

    # Check domain restriction
    if not include_external:
        if include_subdomains:
            # Check if the URL is on the same root domain
            base_root = get_root_domain(base_domain)
            url_root = get_root_domain(parsed.netloc)
            if base_root != url_root:
                return False
        else:
            # Exact domain match required
            if parsed.netloc != base_domain:
                return False

    # Check URL pattern
    if url_pattern and not re.search(url_pattern, url):
        return False

    # Skip non-HTTP(S) URLs
    if parsed.scheme not in ("http", "https"):
        return False

    # Skip common non-page URLs
    skip_extensions = (
        ".pdf", ".doc", ".docx", ".xls", ".xlsx",
        ".zip", ".rar", ".exe", ".dmg", ".pkg",
        ".jpg", ".jpeg", ".png", ".gif", ".svg",
        ".mp3", ".mp4", ".avi", ".mov", ".wmv"
    )
    if any(url.lower().endswith(ext) for ext in skip_extensions):
        return False

    return True


def apply_preset_filters(
    payload: DeepCrawlRequest,
) -> tuple[str | None, list[str] | None]:
    """Apply preset filter configurations."""
    if not payload.filter_preset:
        return payload.url_pattern, payload.content_filters

    preset = PRESET_FILTERS.get(payload.filter_preset)
    if not preset:
        return payload.url_pattern, payload.content_filters

    # Combine preset patterns with user patterns
    url_patterns = preset["url_patterns"]
    if payload.url_pattern:
        url_patterns.append(payload.url_pattern)
    combined_url_pattern = "|".join(f"({p})" for p in url_patterns)

    # Combine content filters
    content_filters = preset["content_patterns"].copy()
    if payload.content_filters:
        content_filters.extend(payload.content_filters)

    return combined_url_pattern, content_filters


def _sanitize_metadata(metadata: dict) -> dict:
    """Sanitize metadata to ensure JSON serializability.

    Removes property objects and other non-serializable types that may
    be returned by crawl4AI.
    """
    sanitized = {}
    for key, value in metadata.items():
        # Skip property objects and other non-serializable types
        if isinstance(value, property):
            continue
        # Only include basic JSON-serializable types
        if isinstance(value, str | int | float | bool | type(None)):
            sanitized[key] = value
        elif isinstance(value, list | tuple):
            # Recursively sanitize lists
            sanitized[key] = [
                item for item in value
                if isinstance(item, str | int | float | bool | type(None))
            ]
        elif isinstance(value, dict):
            # Recursively sanitize nested dicts
            sanitized[key] = _sanitize_metadata(value)
    return sanitized


async def crawl_single_page(
    url: str,
    settings: AppSettings,
    headers: dict[str, str] | None,
    reader_mode: bool,
) -> tuple[str | None, set[str], str | None, dict | None]:
    """Crawl a single page and extract content and links."""
    try:
        raw = await perform_crawl(
            url=url,
            settings=settings,
            reader_mode=reader_mode,
            headers=headers,
        )

        results = raw.get("results", [])
        if not results or not results[0].get("success"):
            error = (
                results[0].get("error_message", "Unknown error")
                if results
                else "No results"
            )
            logger.debug("crawl_single_page.error", url=url, error=error)
            return None, set(), None, None

        result = results[0]

        # Extract content
        markdown_data = result.get("markdown", {})
        if isinstance(markdown_data, dict):
            content = markdown_data.get("raw_markdown", "")
        else:
            content = markdown_data or ""

        if not content:
            content = result.get("extracted_content") or ""

        # Extract links from content
        links = extract_links(content, url)

        # Extract metadata - sanitize to ensure JSON serializability
        raw_metadata = result.get("metadata") or {}
        metadata = _sanitize_metadata(raw_metadata)
        title = metadata.get("title") or result.get("title")

        return content, links, title, metadata

    except Exception as exc:
        logger.error("crawl_single_page.failed", url=url, error=str(exc))
        return None, set(), None, None


async def execute_deep_crawl(
    payload: DeepCrawlRequest,
    *,
    settings: AppSettings,
) -> DeepCrawlResponse:
    """Perform deep crawling by following links recursively."""

    start = perf_counter()

    # Apply preset filters if specified
    effective_url_pattern, effective_content_filters = apply_preset_filters(payload)

    # Parse base domain for filtering
    base_parsed = urlparse(str(payload.url))
    base_domain = base_parsed.netloc

    # Initialize crawl state
    visited_urls = set()
    pages = []
    max_depth_reached = 0
    category_counts: dict[str, int] = {}

    # Queue structure: (url, depth)
    queue: deque[tuple[str, int]] = deque()
    queue.append((str(payload.url), 0))

    # Parse sitemap if requested
    if payload.parse_sitemap:
        sitemap_urls = await parse_sitemap(str(payload.url))
        for sitemap_url in sitemap_urls:
            if should_crawl_url(
                sitemap_url,
                base_domain,
                payload.include_external,
                payload.include_subdomains,
                effective_url_pattern,
            ):
                queue.append((sitemap_url, 1))

        if sitemap_urls:
            logger.info(
                "deep_crawl.sitemap_loaded",
                urls_added=len(sitemap_urls),
            )

    # Semaphore for concurrent crawling
    semaphore = asyncio.Semaphore(payload.scrape_concurrency)

    logger.info(
        "deep_crawl.starting",
        url=str(payload.url),
        max_depth=payload.max_depth,
        max_pages=payload.max_pages,
        strategy=payload.strategy,
    )

    async def process_url(url: str, depth: int) -> tuple[CrawledPage | None, set[str]]:
        """Process a single URL and return the page and discovered links."""
        async with semaphore:
            content, links, title, metadata = await crawl_single_page(
                url,
                settings,
                payload.headers,
                payload.reader_mode,
            )

            if content is not None:
                # Check content filters if specified
                if effective_content_filters:
                    content_lower = content.lower()
                    matches_filter = any(
                        f.lower() in content_lower for f in effective_content_filters
                    )
                    if not matches_filter:
                        return None, links  # Skip pages not matching content filters

                # Calculate relevance score if keywords provided
                relevance_score = None
                if payload.keywords:
                    keyword_count = sum(
                        content.lower().count(kw.lower())
                        for kw in payload.keywords
                    )
                    relevance_score = min(keyword_count / 100.0, 1.0)

                # Categorize the page
                category = None
                if payload.categorize_results or payload.smart_url_analysis:
                    # Try URL categorization first
                    category = categorize_url(url, payload.smart_url_analysis)
                    # Fall back to content categorization
                    if not category and payload.categorize_results:
                        category = categorize_content(content, title)

                page = CrawledPage(
                    url=url,  # type: ignore
                    content=content,
                    depth=depth,
                    title=title,
                    relevance_score=relevance_score,
                    metadata=metadata or {},
                    category=category,
                )
                return page, links
            else:
                # Failed to crawl
                page = CrawledPage(
                    url=url,  # type: ignore
                    content="",
                    depth=depth,
                    error="Failed to crawl page",
                )
                return page, set()

    # Main crawl loop
    while queue and len(pages) < payload.max_pages:
        if payload.strategy == "dfs":
            # Pop from end for DFS (stack)
            url, depth = queue.pop()
        else:
            # Pop from beginning for BFS (queue)
            url, depth = queue.popleft()

        # Skip if already visited
        if url in visited_urls:
            continue

        visited_urls.add(url)
        max_depth_reached = max(max_depth_reached, depth)

        # Crawl the page
        page, discovered_links = await process_url(url, depth)
        if page:
            pages.append(page)
            # Track category counts
            if page.category:
                category_counts[page.category] = (
                    category_counts.get(page.category, 0) + 1
                )

        # Add discovered links to queue if not at max depth
        if depth < payload.max_depth and len(pages) < payload.max_pages:
            for link in discovered_links:
                if link not in visited_urls:
                    if should_crawl_url(
                        link,
                        base_domain,
                        payload.include_external,
                        payload.include_subdomains,
                        effective_url_pattern,
                    ):
                        if payload.strategy == "dfs":
                            queue.append((link, depth + 1))
                        else:
                            queue.append((link, depth + 1))


    # Sort pages by relevance if "best" strategy
    if payload.strategy == "best" and payload.keywords:
        pages.sort(key=lambda p: p.relevance_score or 0, reverse=True)

    elapsed_ms = (perf_counter() - start) * 1000

    if not pages:
        logger.warning("deep_crawl.no_results", url=str(payload.url))
        raise CrawlServiceError("Deep crawl returned no results")

    logger.info(
        "deep_crawl.completed",
        url=str(payload.url),
        pages_crawled=len(pages),
        max_depth_reached=max_depth_reached,
        elapsed_ms=elapsed_ms,
    )

    # Add category counts if categorization was enabled
    categories = (
        category_counts if payload.categorize_results and category_counts else None
    )

    response = DeepCrawlResponse(
        starting_url=payload.url,
        pages_crawled=len(pages),
        max_depth_reached=max_depth_reached,
        pages=pages,
        elapsed_ms=elapsed_ms,
        categories=categories,
    )

    return response
