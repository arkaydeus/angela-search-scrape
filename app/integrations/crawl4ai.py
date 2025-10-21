"""Thin asynchronous client for crawl4AI page extraction."""

from __future__ import annotations

from typing import Any

import httpx
import structlog

from app.config import AppSettings
from app.services.errors import CrawlServiceError

logger = structlog.get_logger(__name__)


async def perform_crawl(
    *,
    url: str,
    settings: AppSettings,
    reader_mode: bool,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Execute a crawl4AI extraction request and return the raw payload."""

    payload: dict[str, Any] = {
        "urls": [url],
        "reader_mode": reader_mode,
    }

    if headers:
        payload["headers"] = headers

    request_headers: dict[str, str] = {"Content-Type": "application/json"}
    if settings.crawl4ai_api_key:
        request_headers["Authorization"] = f"Bearer {settings.crawl4ai_api_key}"

    logger.debug("crawl4ai.request", url=url, reader_mode=reader_mode)

    try:
        async with httpx.AsyncClient(
            base_url=str(settings.crawl4ai_base_url),
            timeout=settings.crawl4ai_timeout,
        ) as client:
            response = await client.post(
                "/crawl", json=payload, headers=request_headers
            )
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPStatusError as exc:  # pragma: no cover - error path
        status = exc.response.status_code
        logger.warning(
            "crawl4ai.http_error",
            status=status,
            body=exc.response.text,
        )
        raise CrawlServiceError(
            f"crawl4AI returned status {status}",
            status_code=status,
            details={"body": exc.response.text},
        ) from exc
    except httpx.HTTPError as exc:  # pragma: no cover - network failure
        logger.error("crawl4ai.network_error", error=str(exc))
        raise CrawlServiceError("Unable to reach crawl4AI") from exc

    logger.debug("crawl4ai.response", keys=list(data.keys()))
    return data
