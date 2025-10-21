"""Aggregation service combining search and crawl operations."""

from __future__ import annotations

import asyncio
from time import perf_counter

from app.config import AppSettings
from app.models.schemas import (
    ScrapeRequest,
    SearchRequest,
    SearchScrapeItem,
    SearchScrapeRequest,
    SearchScrapeResponse,
)
from app.services.crawl import execute_scrape
from app.services.errors import (
    AggregationServiceError,
    CrawlServiceError,
    SearchServiceError,
)
from app.services.search import execute_search


async def execute_search_scrape(
    payload: SearchScrapeRequest,
    *,
    settings: AppSettings,
) -> SearchScrapeResponse:
    """Perform search then scrape each result asynchronously."""

    start = perf_counter()

    search_request = SearchRequest(
        query=payload.query,
        limit=payload.limit,
        engines=payload.engines,
        language=payload.language,
        categories=payload.categories,
    )

    try:
        search_response = await execute_search(search_request, settings=settings)
    except SearchServiceError as exc:
        raise AggregationServiceError(
            "Search phase failed", status_code=exc.status_code, details=exc.details
        ) from exc

    concurrency = payload.scrape_concurrency
    semaphore = asyncio.Semaphore(concurrency)

    async def scrape_item(result_index: int) -> SearchScrapeItem:
        result = search_response.results[result_index]
        request = ScrapeRequest(
            url=result.url, reader_mode=payload.reader_mode, headers=None
        )
        async with semaphore:
            try:
                scrape_response = await execute_scrape(request, settings=settings)
                return SearchScrapeItem(search=result, scrape=scrape_response)
            except CrawlServiceError as exc:
                return SearchScrapeItem(search=result, error=str(exc))

    tasks = [scrape_item(i) for i in range(len(search_response.results))]
    items: list[SearchScrapeItem] = await asyncio.gather(*tasks)

    elapsed_ms = (perf_counter() - start) * 1000
    return SearchScrapeResponse(query=payload.query, items=items, elapsed_ms=elapsed_ms)
