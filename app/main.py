"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from typing import Any

import structlog
from fastapi import FastAPI

from app.api.search import router as search_router


def configure_logging() -> None:
    """Set up structured logging with structlog."""

    processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        cache_logger_on_first_use=True,
    )


def create_app() -> FastAPI:
    """Factory for the FastAPI app."""

    configure_logging()
    app = FastAPI(title="Angela Search & Scrape API", version="0.1.0")
    app.include_router(search_router)
    return app


app = create_app()
