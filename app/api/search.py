"""API route definitions."""

from fastapi import APIRouter, Depends, HTTPException
import structlog

from app.config import AppSettings, get_settings
from app.models.schemas import (
    ErrorResponse,
    ScrapeRequest,
    ScrapeResponse,
    SearchRequest,
    SearchResponse,
    SearchScrapeRequest,
    SearchScrapeResponse,
)
from app.services.crawl import execute_scrape
from app.services.errors import AggregationServiceError, CrawlServiceError, SearchServiceError
from app.services.search import execute_search
from app.services.search_scrape import execute_search_scrape

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/v1", tags=["search"])


@router.post(
    "/search",
    response_model=SearchResponse,
    responses={502: {"model": ErrorResponse}},
)
async def search_endpoint(
    payload: SearchRequest,
    settings: AppSettings = Depends(get_settings),
) -> SearchResponse:
    """Run a SearXNG search."""

    try:
        return await execute_search(payload, settings=settings)
    except SearchServiceError as exc:
        logger.warning("search.failed", error=str(exc))
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.post(
    "/scrape",
    response_model=ScrapeResponse,
    responses={502: {"model": ErrorResponse}},
)
async def scrape_endpoint(
    payload: ScrapeRequest,
    settings: AppSettings = Depends(get_settings),
) -> ScrapeResponse:
    """Extract a page using crawl4AI."""

    try:
        return await execute_scrape(payload, settings=settings)
    except CrawlServiceError as exc:
        logger.warning("scrape.failed", error=str(exc))
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.post(
    "/search-scrape",
    response_model=SearchScrapeResponse,
    responses={502: {"model": ErrorResponse}},
)
async def search_scrape_endpoint(
    payload: SearchScrapeRequest,
    settings: AppSettings = Depends(get_settings),
) -> SearchScrapeResponse:
    """Search via SearXNG then scrape each result."""

    try:
        return await execute_search_scrape(payload, settings=settings)
    except AggregationServiceError as exc:
        logger.error("search_scrape.failed", error=str(exc))
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
