"""Business logic for crawl operations."""

from __future__ import annotations

from time import perf_counter
from typing import Any

from app.config import AppSettings
from app.integrations.crawl4ai import perform_crawl
from app.models.schemas import ScrapeRequest, ScrapeResponse
from app.services.errors import CrawlServiceError


def _sanitize_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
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
                item
                for item in value
                if isinstance(item, str | int | float | bool | type(None))
            ]
        elif isinstance(value, dict):
            # Recursively sanitize nested dicts
            sanitized[key] = _sanitize_metadata(value)
    return sanitized


async def execute_scrape(
    payload: ScrapeRequest,
    *,
    settings: AppSettings,
) -> ScrapeResponse:
    """Trigger crawl4AI extraction and normalize the response."""

    start = perf_counter()

    raw = await perform_crawl(
        url=str(payload.url),
        settings=settings,
        reader_mode=payload.reader_mode,
        headers=payload.headers,
    )

    # crawl4AI returns results array
    results = raw.get("results", [])
    if not results:
        raise CrawlServiceError("crawl4AI returned no results")

    result = results[0]
    if not result.get("success"):
        error_msg = result.get("error_message", "Unknown error")
        raise CrawlServiceError(f"crawl4AI failed: {error_msg}")

    # Get content from markdown or extracted_content
    markdown_data = result.get("markdown", {})
    if isinstance(markdown_data, dict):
        content = markdown_data.get("raw_markdown", "")
    else:
        content = markdown_data or ""

    if not content:
        content = result.get("extracted_content") or ""

    if not content:
        raise CrawlServiceError("crawl4AI returned an empty body")

    # Sanitize metadata to ensure JSON serializability
    raw_metadata = result.get("metadata") or {}
    metadata = _sanitize_metadata(raw_metadata)
    elapsed_ms = (perf_counter() - start) * 1000

    return ScrapeResponse(
        url=payload.url,
        content=content,
        metadata=metadata,
        elapsed_ms=elapsed_ms,
    )
