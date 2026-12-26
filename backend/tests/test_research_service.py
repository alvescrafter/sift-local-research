import asyncio

from app.extraction.reader import ExtractedPage
from app.extraction.safe_fetch import Download
from app.research.service import ResearchService
from app.schemas import CreateConversation, ResearchMode, SearchResult, Settings
from app.search.base import SearchProvider
from app.storage.repository import create_conversation
from app.storage.research import create_run, get_run


class FakeSearch(SearchProvider):
    name = "fixture"

    async def search(self, query, settings, limit=8):
        return [
            SearchResult(
                title="Python async documentation",
                url="https://docs.example.org/async",
                snippet="How to use async for in Python",
            )
        ]


class FakeFetcher:
    async def fetch(self, url, timeout=20):
        return Download(url, b"unused", "text/html", 200)


class FakeProvider:
    async def stream_chat(self, messages, model, options, cancel=None):
        evidence = messages[-1]["content"]
        assert "async for" in evidence
        assert "untrusted reference data" in messages[0]["content"]
        yield "Python uses async for [S1]."


async def test_complete_research_vertical_slice(db_session, monkeypatch):
    monkeypatch.setattr(
        "app.research.service.extract_page",
        lambda _: asyncio.sleep(
            0,
            result=ExtractedPage(
                "https://docs.example.org/async",
                "Python asynchronous iteration",
                "Python supports asynchronous iteration with async for. An asynchronous iterator produces values as they become available. This is useful for streaming responses and other I/O bound workloads.",
            ),
        ),
    )
    monkeypatch.setattr("app.research.service.get_provider", lambda _: FakeProvider())
    conversation = await create_conversation(
        db_session, CreateConversation(title="Async research", mode="research")
    )
    await create_run(
        db_session, "run-1", conversation.id, "How does Python async iteration work?", "fast", {}
    )
    service = ResearchService([FakeSearch()], FakeFetcher())
    events = [
        event
        async for event in service.run(
            db_session,
            "run-1",
            "How does Python async iteration work?",
            Settings(model="local-model"),
            ResearchMode.FAST,
            ["Python async iteration"],
        )
    ]
    assert events[-1]["type"] == "done"
    assert events[-1]["status"] == "complete"
    assert events[-1]["content"] == "Python uses async for [S1]."
    assert events[-1]["sources"][0]["id"] == "S1"
    assert "async for" in events[-1]["passages"][0]["text"]
    assert (await get_run(db_session, "run-1")).answer == "Python uses async for [S1]."


class EmptySearch(SearchProvider):
    name = "empty"

    async def search(self, query, settings, limit=8):
        return []


async def test_no_evidence_never_calls_model(db_session):
    conversation = await create_conversation(
        db_session, CreateConversation(title="No evidence", mode="research")
    )
    await create_run(db_session, "run-2", conversation.id, "Unknown", "fast", {})
    service = ResearchService([EmptySearch()], FakeFetcher())
    events = [
        event
        async for event in service.run(
            db_session,
            "run-2",
            "Unknown",
            Settings(model="local-model"),
            ResearchMode.FAST,
            ["Unknown"],
        )
    ]
    assert events[-1]["status"] == "no_evidence"
    assert not any(event["type"] == "delta" for event in events)
