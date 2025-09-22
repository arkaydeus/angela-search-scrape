"""Shared API schema definitions."""

from typing import Any, Dict, List, Optional

from pydantic import AnyHttpUrl, BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=512)
    limit: Optional[int] = Field(None, ge=1, le=20)
    engines: Optional[str] = Field(None, description="Comma-separated list of SearXNG engines")
    language: Optional[str] = Field(None, description="Override the default SearXNG language")
    categories: Optional[str] = Field(None, description="Comma-separated list of SearXNG categories")


class SearchResult(BaseModel):
    title: str
    url: AnyHttpUrl
    snippet: Optional[str] = None
    engine: Optional[str] = None
    score: Optional[float] = None


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    elapsed_ms: float


class ScrapeRequest(BaseModel):
    url: AnyHttpUrl
    reader_mode: bool = True
    headers: Dict[str, str] | None = None


class ScrapeResponse(BaseModel):
    url: AnyHttpUrl
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    elapsed_ms: float


class SearchScrapeRequest(SearchRequest):
    reader_mode: bool = True
    scrape_concurrency: int = Field(5, ge=1, le=10)


class SearchScrapeItem(BaseModel):
    search: SearchResult
    scrape: Optional[ScrapeResponse] = None
    error: Optional[str] = None


class SearchScrapeResponse(BaseModel):
    query: str
    items: List[SearchScrapeItem]
    elapsed_ms: float


class ErrorResponse(BaseModel):
    detail: str
