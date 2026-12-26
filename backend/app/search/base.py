import asyncio
from abc import ABC, abstractmethod

import httpx

from app.errors import AppError
from app.schemas import SearchResult, Settings
from app.storage.cache import get_cache, set_cache
from app.storage.db import database
from app.utils import dumps


class SearchProvider(ABC):
    name: str

    @abstractmethod
    async def search(self, query: str, settings: Settings, limit: int = 8) -> list[SearchResult]:
        pass


class SearXNGProvider(SearchProvider):
    name = "searxng"

    async def search(self, query: str, settings: Settings, limit: int = 8) -> list[SearchResult]:
        base = settings.searxng_url.rstrip("/")
        if not base.startswith(("http://", "https://")):
            raise AppError("SearXNG URL must use HTTP or HTTPS.", code="invalid_search_url")
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(
                    settings.request_timeout, connect=min(5, settings.request_timeout)
                ),
                headers={"Accept": "application/json"},
            ) as client:
                response = await client.get(f"{base}/search", params={"q": query, "format": "json"})
                response.raise_for_status()
                payload = response.json()
            if not isinstance(payload, dict) or not isinstance(payload.get("results", []), list):
                raise ValueError("SearXNG returned an unexpected response")
            results = []
            for index, item in enumerate(payload.get("results", [])[:limit]):
                if not isinstance(item, dict) or not item.get("url"):
                    continue
                results.append(
                    SearchResult(
                        title=str(item.get("title") or item["url"])[:500],
                        url=str(item["url"]),
                        snippet=str(item.get("content") or "")[:3000],
                        provider=self.name,
                        position=index + 1,
                        query=query,
                        published_at=item.get("publishedDate"),
                    )
                )
            return results
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise AppError(
                f"SearXNG search failed at {base}. Check the URL and enable its JSON format.",
                status_code=503,
                code="search_unavailable",
            ) from exc


async def search_all(
    providers: list[SearchProvider],
    queries: list[str],
    settings: Settings,
    limit: int = 8,
) -> tuple[list[SearchResult], list[str]]:
    async def run(provider: SearchProvider, query: str) -> list[SearchResult]:
        key = dumps({"provider": provider.name, "query": query, "limit": limit})
        try:
            async with database.session() as cache_session:
                cached = await get_cache(cache_session, "search", key)
            if cached is not None:
                return [SearchResult.model_validate(item) for item in cached]
            results = await provider.search(query, settings, limit)
            async with database.session() as cache_session:
                await set_cache(
                    cache_session,
                    "search",
                    key,
                    [item.model_dump(mode="json") for item in results],
                    # Empty results use a short negative TTL.
                    settings.cache_ttl_seconds if results else min(60, settings.cache_ttl_seconds),
                )
            return results
        except AppError as exc:
            failures.append(exc.message)
            return []
        except Exception:
            failures.append(f"{provider.name} failed unexpectedly.")
            return []

    failures: list[str] = []
    jobs = [run(provider, query) for provider in providers for query in queries]
    batches = await asyncio.gather(*jobs)
    warnings: list[str] = list(dict.fromkeys(failures))
    if not any(batches):
        warnings.append(
            "No search results were returned. Check SearXNG and any enabled search providers."
        )
    return [item for batch in batches for item in batch], warnings
