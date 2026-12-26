from app.extraction.reader import extract_html
from app.extraction.safe_fetch import Download
from app.research.citations import CitationRegistry
from app.research.evidence import select_passages
from app.schemas import Source


def test_extracts_readable_html_not_scripts():
    download = Download(
        "https://example.com/doc",
        b"""<html><head><title>Safe extraction</title><script>window.evil=true</script></head><body><nav>Navigation</nav><main><h1>Retrieval guide</h1><p>BM25 ranks passages using term frequency and inverse document frequency. This provides a useful lexical baseline for selecting relevant evidence from fetched pages without requiring an embedding database.</p></main></body></html>""",
        "text/html",
        200,
    )
    page = extract_html(download)
    # The extractor may choose a document's main heading over its browser title.
    assert page.title in {"Safe extraction", "Retrieval guide"}
    assert "BM25 ranks passages" in page.text
    assert "window.evil" not in page.text


def test_evidence_selection_preserves_exact_passage_mapping():
    text = "Unrelated filler paragraph that contains enough text to be considered as a readable paragraph.\n\nPython supports asynchronous iteration with async for and asynchronous context managers with async with. These features are useful when consuming a streaming HTTP response."
    passages = select_passages([("S1", text)], "How does Python async iteration work?", [], 2000)
    assert passages
    assert passages[0].source_id == "S1"
    assert "async for" in passages[0].text


def test_unknown_citations_are_warned_not_registered():
    registry = CitationRegistry(
        sources=[
            Source(
                id="S1",
                run_id="r",
                url="https://example.com",
                canonical_url="https://example.com/",
                title="Source",
                domain="example.com",
            )
        ]
    )
    answer = registry.validate_answer("Known [S1], invented [S99].")
    assert "[S99]" in answer
    assert "S99" in registry.warnings[0]
    assert registry.valid_ids == {"S1"}
