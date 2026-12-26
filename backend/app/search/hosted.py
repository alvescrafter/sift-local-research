import httpx

from app.errors import AppError
from app.schemas import SearchResult, Settings
from app.search.base import SearchProvider


class HostedSearchProvider(SearchProvider):
    async def _request(self, method: str, url: str, **kwargs) -> dict:
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.request(method, url, **kwargs)
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, dict):
                    raise ValueError("Unexpected response")
                return payload
        except (httpx.HTTPError, ValueError) as exc:
            raise AppError(
                f"{self.name} search failed; other providers may still return results.",
                code="search_provider_failed",
            ) from exc


class BraveProvider(HostedSearchProvider):
    name = "brave"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def search(self, query: str, settings: Settings, limit: int = 8) -> list[SearchResult]:
        payload = await self._request(
            "GET",
            "https://api.search.brave.com/res/v1/web/search",
            params={"q": query, "count": limit},
            headers={"X-Subscription-Token": self.api_key, "Accept": "application/json"},
        )
        return [
            SearchResult(
                title=item.get("title") or item["url"],
                url=item["url"],
                snippet=item.get("description") or "",
                provider=self.name,
                position=index + 1,
                query=query,
                published_at=item.get("age"),
            )
            for index, item in enumerate(payload.get("web", {}).get("results", [])[:limit])
            if item.get("url")
        ]


class TavilyProvider(HostedSearchProvider):
    name = "tavily"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def search(self, query: str, settings: Settings, limit: int = 8) -> list[SearchResult]:
        payload = await self._request(
            "POST",
            "https://api.tavily.com/search",
            json={"query": query, "max_results": limit, "include_answer": False},
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        return [
            SearchResult(
                title=item.get("title") or item["url"],
                url=item["url"],
                snippet=item.get("content") or "",
                provider=self.name,
                position=index + 1,
                query=query,
                published_at=item.get("published_date"),
                score=float(item.get("score") or 0),
            )
            for index, item in enumerate(payload.get("results", [])[:limit])
            if item.get("url")
        ]


class ExaProvider(HostedSearchProvider):
    name = "exa"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def search(self, query: str, settings: Settings, limit: int = 8) -> list[SearchResult]:
        payload = await self._request(
            "POST",
            "https://api.exa.ai/search",
            json={
                "query": query,
                "numResults": limit,
                "contents": {"text": {"maxCharacters": 1000}},
            },
            headers={"x-api-key": self.api_key, "Content-Type": "application/json"},
        )
        return [
            SearchResult(
                title=item.get("title") or item["url"],
                url=item["url"],
                snippet=item.get("text") or item.get("summary") or "",
                provider=self.name,
                position=index + 1,
                query=query,
                published_at=item.get("publishedDate"),
            )
            for index, item in enumerate(payload.get("results", [])[:limit])
            if item.get("url")
        ]
