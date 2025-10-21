from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient, Response

from app.config import AppSettings, get_settings
from app.main import create_app

pytestmark = pytest.mark.asyncio


def build_settings() -> AppSettings:
    return AppSettings(
        searxng_base_url="https://searx.example.com",
        searxng_engines="bing,google",
        searxng_language="en",
        crawl4ai_base_url="https://crawl.example.com",
        crawl4ai_api_key="test-key",
        max_search_results=5,
    )


async def invoke(
    client: AsyncClient, endpoint: str, payload: dict[str, Any]
) -> Response:
    return await client.post(endpoint, json=payload)


async def test_search_endpoint_returns_results(respx_mock):
    settings = build_settings()
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings

    respx_mock.get("https://searx.example.com/search").mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {
                        "title": "FastAPI Docs",
                        "url": "https://fastapi.tiangolo.com/",
                        "content": "FastAPI documentation",
                        "engine": "bing",
                    }
                ]
            },
        )
    )

    async with AsyncClient(app=app, base_url="http://testserver") as client:
        response = await invoke(client, "/v1/search", {"query": "fastapi"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["results"][0]["url"] == "https://fastapi.tiangolo.com/"


async def test_scrape_endpoint_returns_content(respx_mock):
    settings = build_settings()
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings

    respx_mock.post("https://crawl.example.com/crawl").mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {
                        "success": True,
                        "markdown": {"raw_markdown": "# Hello World"},
                        "metadata": {"lang": "en"},
                    }
                ]
            },
        )
    )

    async with AsyncClient(app=app, base_url="http://testserver") as client:
        response = await invoke(
            client,
            "/v1/scrape",
            {"url": "https://example.com", "reader_mode": True},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["content"] == "# Hello World"
    assert payload["metadata"]["lang"] == "en"


async def test_search_scrape_endpoint_combines_results(respx_mock):
    settings = build_settings()
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings

    respx_mock.get("https://searx.example.com/search").mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {
                        "title": "Example",
                        "url": "https://example.com",
                        "content": "Example snippet",
                        "engine": "google",
                    },
                    {
                        "title": "Example 2",
                        "url": "https://example.org",
                        "content": "Example snippet 2",
                        "engine": "bing",
                    },
                ]
            },
        )
    )

    respx_mock.post("https://crawl.example.com/crawl").mock(
        side_effect=[
            Response(
                200,
                json={
                    "results": [
                        {
                            "success": True,
                            "markdown": {"raw_markdown": "First page"},
                            "metadata": {"lang": "en"},
                        }
                    ]
                },
            ),
            Response(
                200,
                json={
                    "results": [
                        {
                            "success": True,
                            "markdown": {"raw_markdown": "Second page"},
                            "metadata": {"lang": "en"},
                        }
                    ]
                },
            ),
        ]
    )

    async with AsyncClient(app=app, base_url="http://testserver") as client:
        response = await invoke(
            client,
            "/v1/search-scrape",
            {"query": "example", "reader_mode": True, "limit": 2},
        )

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["items"]) == 2
    assert payload["items"][0]["scrape"]["content"] == "First page"
