"""Domain-specific service exceptions."""

from typing import Optional


class ServiceError(Exception):
    """Base service exception with optional status context."""

    def __init__(self, message: str, *, status_code: int = 502, details: Optional[dict] = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class SearchServiceError(ServiceError):
    """Raised when SearXNG interactions fail."""


class CrawlServiceError(ServiceError):
    """Raised when crawl4AI interactions fail."""


class AggregationServiceError(ServiceError):
    """Raised when combined search and scrape operations fail."""
