"""Thin asynchronous client for SearXNG."""

from __future__ import annotations

from typing import Any, Dict, Optional

import httpx
import structlog

from app.config import AppSettings
from app.services.errors import SearchServiceError

logger = structlog.get_logger(__name__)


async def perform_search(
    *,
    query: str,
    settings: AppSettings,
    limit: int,
    engines: Optional[str] = None,
    language: Optional[str] = None,
    categories: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute a SearXNG search request and return the raw payload."""

    params: Dict[str, Any] = {
        "q": query,
        "format": "json",
        "language": language or settings.searxng_language,
        "safesearch": 0,
        "page": 1,
    }

    if engines or settings.searxng_engines:
        params["engines"] = engines or settings.searxng_engines

    if categories or settings.searxng_categories:
        params["categories"] = categories or settings.searxng_categories

    if limit:
        params["limit"] = limit

    logger.debug("searxng.request", params=params)

    # SearXNG requires specific headers for API access
    headers = {
        "User-Agent": settings.searxng_user_agent,
        "Accept": "application/json",
    }

    try:
        async with httpx.AsyncClient(
            base_url=str(settings.searxng_base_url),
            timeout=settings.searxng_timeout,
        ) as client:
            # Use GET method for API access with JSON format enabled
            response = await client.get("/search", params=params, headers=headers)
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:  # pragma: no cover - error path
        status = exc.response.status_code
        logger.warning(
            "searxng.http_error",
            status=status,
            response_text=exc.response.text,
        )
        raise SearchServiceError(
            f"SearXNG returned status {status}",
            status_code=status,
            details={"body": exc.response.text},
        ) from exc
    except httpx.HTTPError as exc:  # pragma: no cover - network failure
        logger.error("searxng.network_error", error=str(exc))
        raise SearchServiceError("Unable to reach SearXNG") from exc

    logger.debug("searxng.response", result_count=len(payload.get("results", [])))
    return payload
