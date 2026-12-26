from app.research.planner import fallback_queries, parse_string_list
from app.schemas import SearchResult
from app.search.ranking import canonicalize_url, deduplicate_and_rank


def test_canonicalization_preserves_semantic_query_parameters():
    assert (
        canonicalize_url("HTTPS://Example.COM:443/article/?utm_source=mail&id=4#section")
        == "https://example.com/article?id=4"
    )
    assert canonicalize_url("http://example.com:80/") == "http://example.com/"
    assert canonicalize_url("file:///etc/passwd") == ""


def test_deduplicates_across_providers_and_limits_domains():
    results = [
        SearchResult(
            title="Python async",
            url="https://docs.python.org/3/library/asyncio.html?utm_source=a",
            snippet="Async programming",
            provider="searxng",
            position=1,
        ),
        SearchResult(
            title="Python async duplicate",
            url="https://docs.python.org/3/library/asyncio.html#task",
            snippet="Async programming official documentation",
            provider="brave",
            position=1,
        ),
        SearchResult(
            title="Other source",
            url="https://example.org/async",
            snippet="Async programming explanation",
            provider="searxng",
            position=2,
        ),
    ]
    ranked = deduplicate_and_rank(results, "Python async programming")
    assert len(ranked) == 2
    assert ranked[0].url == "https://docs.python.org/3/library/asyncio.html"
    assert ranked[0].provider == "searxng"


def test_planner_parser_handles_fences_and_rejects_prose():
    assert parse_string_list('```json\n{"queries":["first", "second"]}\n```', "queries", 2) == [
        "first",
        "second",
    ]
    assert parse_string_list("I will search for you", "queries", 3) == []
    assert fallback_queries("A sufficiently detailed user question", 2)[1].endswith(
        "official documentation"
    )
