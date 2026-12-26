from datetime import date

from app.schemas import SearchResult, Settings


def normalize_domain(value: str) -> str:
    return value.strip().lower().removeprefix("www.").removeprefix("@").strip(".")


def filter_results(results: list[SearchResult], settings: Settings) -> list[SearchResult]:
    include = {
        normalize_domain(item) for item in settings.include_domains if normalize_domain(item)
    }
    exclude = {
        normalize_domain(item) for item in settings.exclude_domains if normalize_domain(item)
    }
    filtered = []
    for result in results:
        from urllib.parse import urlsplit

        host = (urlsplit(result.url).hostname or "").lower().removeprefix("www.")
        if include and not any(host == domain or host.endswith(f".{domain}") for domain in include):
            continue
        if any(host == domain or host.endswith(f".{domain}") for domain in exclude):
            continue
        if result.published_at:
            try:
                published = date.fromisoformat(result.published_at[:10])
                if settings.date_from and published < date.fromisoformat(settings.date_from):
                    continue
                if settings.date_to and published > date.fromisoformat(settings.date_to):
                    continue
            except ValueError:
                pass
        filtered.append(result)
    return filtered
