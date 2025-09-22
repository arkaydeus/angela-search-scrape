"""Business logic for search operations."""

from __future__ import annotations

from time import perf_counter
from typing import Optional

from app.config import AppSettings
from app.integrations.searxng import perform_search
from app.models.schemas import SearchRequest, SearchResponse, SearchResult
from app.services.errors import SearchServiceError


async def execute_search(
    payload: SearchRequest,
    *,
    settings: AppSettings,
) -> SearchResponse:
    """Run a SearXNG search and normalize the response."""

    limit = payload.limit or settings.max_search_results
    start = perf_counter()

    raw = await perform_search(
        query=payload.query,
        settings=settings,
        limit=limit,
        engines=payload.engines,
        language=payload.language,
        categories=payload.categories,
    )

    normalized_results: list[SearchResult] = []
    for item in raw.get("results", [])[:limit]:
        url = item.get("url")
        title = item.get("title") or item.get("parsed_title") or payload.query
        snippet_parts = [
            item.get("content") or "",
            item.get("snippet") or "",
        ]
        snippet = next((part for part in snippet_parts if part), None)

        if not url:
            continue

        normalized_results.append(
            SearchResult(
                title=title,
                url=url,
                snippet=snippet,
                engine=item.get("engine"),
                score=item.get("score"),
            )
        )

    elapsed_ms = (perf_counter() - start) * 1000
    return SearchResponse(query=payload.query, results=normalized_results, elapsed_ms=elapsed_ms)
