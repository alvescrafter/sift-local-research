from app.schemas import Settings
from app.search.base import SearXNGProvider
from app.search.hosted import BraveProvider


async def test_searxng_normalizes_json(respx_mock):
    respx_mock.get("http://127.0.0.1:8080/search").respond(
        json={
            "results": [
                {"title": "Result", "url": "https://example.com", "content": "Evidence snippet"}
            ]
        }
    )
    results = await SearXNGProvider().search("test", Settings())
    assert results[0].url == "https://example.com"
    assert results[0].provider == "searxng"


async def test_brave_adapter_uses_fixture_without_exposing_key(respx_mock):
    route = respx_mock.get("https://api.search.brave.com/res/v1/web/search").respond(
        json={
            "web": {
                "results": [
                    {"title": "Result", "url": "https://example.com", "description": "Description"}
                ]
            }
        }
    )
    results = await BraveProvider("secret-key").search("test", Settings())
    assert results[0].provider == "brave"
    assert route.calls[0].request.headers["X-Subscription-Token"] == "secret-key"
