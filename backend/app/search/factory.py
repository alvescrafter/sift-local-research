from app.config import config
from app.search.base import SearchProvider, SearXNGProvider
from app.search.hosted import BraveProvider, ExaProvider, TavilyProvider


def configured_search_providers(names: list[str]) -> list[SearchProvider]:
    providers: list[SearchProvider] = []
    for name in names:
        if name == "searxng":
            providers.append(SearXNGProvider())
        elif name == "brave" and config.brave_api_key:
            providers.append(BraveProvider(config.brave_api_key))
        elif name == "tavily" and config.tavily_api_key:
            providers.append(TavilyProvider(config.tavily_api_key))
        elif name == "exa" and config.exa_api_key:
            providers.append(ExaProvider(config.exa_api_key))
    return providers or [SearXNGProvider()]
