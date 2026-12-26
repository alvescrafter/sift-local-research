import re
from collections import defaultdict
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.schemas import SearchResult

TRACKING_PARAMS = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "ref_src", "spm"}


def canonicalize_url(url: str) -> str:
    parsed = urlsplit(url.strip())
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host or scheme not in ("http", "https"):
        return ""
    try:
        port = parsed.port
    except ValueError:
        return ""
    default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    netloc = f"[{host}]" if ":" in host else host
    if port and not default_port:
        netloc += f":{port}"
    path = re.sub(r"/{2,}", "/", parsed.path or "/")
    if path != "/":
        path = path.rstrip("/")
    params = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in TRACKING_PARAMS
    ]
    return urlunsplit((scheme, netloc, path, urlencode(sorted(params)), ""))


def domain(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def result_terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9][a-z0-9'_-]{2,}", text.lower()))


def deduplicate_and_rank(
    results: list[SearchResult], question: str, per_domain: int = 3
) -> list[SearchResult]:
    merged: dict[str, SearchResult] = {}
    ranks: dict[str, list[float]] = defaultdict(list)
    for result in results:
        canonical = canonicalize_url(result.url)
        if not canonical:
            continue
        result.url = canonical
        ranks[canonical].append(1 / (60 + max(1, result.position)))
        existing = merged.get(canonical)
        if existing is None:
            merged[canonical] = result
        else:
            if len(result.snippet) > len(existing.snippet):
                existing.snippet = result.snippet
            if result.published_at and not existing.published_at:
                existing.published_at = result.published_at
    question_terms = result_terms(question)
    counts: dict[str, int] = defaultdict(int)
    ranked = []
    for url, result in merged.items():
        terms = result_terms(f"{result.title} {result.snippet}")
        lexical = len(question_terms & terms) / max(1, len(question_terms))
        result.score = round(sum(ranks[url]) * 10 + lexical * 3, 5)
        ranked.append(result)
    ranked.sort(key=lambda result: result.score, reverse=True)
    diverse = []
    for result in ranked:
        host = domain(result.url)
        if counts[host] >= per_domain:
            continue
        counts[host] += 1
        diverse.append(result)
    return diverse
