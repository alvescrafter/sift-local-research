import asyncio
from collections.abc import AsyncIterator
from dataclasses import asdict

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import AppError
from app.extraction.reader import extract_page
from app.extraction.safe_fetch import SafeFetcher
from app.providers.context import provider_options
from app.providers.factory import get_provider
from app.research.citations import CitationRegistry
from app.research.evidence import select_passages
from app.research.filters import filter_results
from app.research.planner import budget_for, generate_plan, review_coverage, synthesis_messages
from app.schemas import ResearchMode, Settings, Source
from app.search.base import SearchProvider, search_all
from app.search.ranking import canonicalize_url, deduplicate_and_rank, domain
from app.storage.cache import get_cache, set_cache
from app.storage.research import update_run


async def run_with_deadline(
    stream: AsyncIterator[dict], cancel: asyncio.Event, seconds: float
) -> AsyncIterator[dict]:
    """Cancel in-flight work when the overall research deadline expires."""

    async def next_event(iterator):
        return await anext(iterator)

    iterator = stream.__aiter__()
    pending: asyncio.Task | None = None
    try:
        while True:
            pending = asyncio.create_task(next_event(iterator))
            done, _ = await asyncio.wait({pending}, timeout=seconds)
            if not done:
                pending.cancel()
                await asyncio.gather(pending, return_exceptions=True)
                cancel.set()
                yield {
                    "type": "error",
                    "code": "research_timeout",
                    "message": "The overall research deadline was reached. Try a smaller research mode.",
                }
                return
            try:
                yield pending.result()
            except StopAsyncIteration:
                return
            if cancel.is_set():
                return
    finally:
        if pending and not pending.done():
            pending.cancel()
            await asyncio.gather(pending, return_exceptions=True)
        await stream.aclose()


def near_duplicate(text: str, previous: list[str]) -> bool:
    words = text.lower().split()
    shingles = {" ".join(words[index : index + 8]) for index in range(max(1, len(words) - 7))}
    if not shingles:
        return False
    for other in previous:
        other_words = other.lower().split()
        other_shingles = {
            " ".join(other_words[index : index + 8])
            for index in range(max(1, len(other_words) - 7))
        }
        if (
            other_shingles
            and len(shingles & other_shingles) / min(len(shingles), len(other_shingles)) > 0.85
        ):
            return True
    return False


class ResearchService:
    def __init__(self, providers: list[SearchProvider], fetcher: SafeFetcher | None = None) -> None:
        self.providers = providers
        self.fetcher = fetcher or SafeFetcher()

    async def run(
        self,
        session: AsyncSession,
        run_id: str,
        question: str,
        settings: Settings,
        mode: ResearchMode,
        initial_queries: list[str] | None = None,
        refresh_cache: bool = False,
        cancel: asyncio.Event | None = None,
    ) -> AsyncIterator[dict]:
        registry = CitationRegistry()
        budget = budget_for(settings, mode)
        queries = initial_queries or []
        planning_notice = None
        if not queries:
            yield {"type": "status", "stage": "planning", "message": "Planning search queries..."}
            queries, planning_notice = await generate_plan(question, settings, mode)
        if planning_notice:
            registry.warnings.append(planning_notice)
        yield {"type": "queries", "queries": queries, "editable": False}
        await update_run(session, run_id, queries=queries)
        extracted_texts: dict[str, str] = {}
        documents: list[tuple[str, str]] = []
        seen_urls: set[str] = set()
        source_counter = 0
        pages_fetched = 0
        round_number = 0

        while round_number < budget.max_rounds and not (cancel and cancel.is_set()):
            round_number += 1
            yield {
                "type": "status",
                "stage": "searching",
                "message": f"Searching round {round_number}/{budget.max_rounds}...",
                "round": round_number,
            }
            raw_results, warnings = await search_all(self.providers, queries, settings, limit=8)
            registry.warnings.extend(
                warning for warning in warnings if warning not in registry.warnings
            )
            results = filter_results(deduplicate_and_rank(raw_results, question), settings)
            results = [result for result in results if result.url not in seen_urls]
            seen_urls.update(result.url for result in results)
            capacity = budget.max_pages - pages_fetched
            candidates = results[:capacity]
            yield {"type": "search_results", "count": len(results), "round": round_number}
            if not candidates and not documents:
                break

            async def fetch_one(result):
                canonical = canonicalize_url(result.url)
                if not refresh_cache:
                    cached = await get_cache(session, "page", canonical)
                    if cached:
                        return result, cached, True, None
                try:
                    download = await self.fetcher.fetch(canonical, settings.request_timeout)
                    page = await extract_page(download)
                    value = asdict(page)
                    await set_cache(session, "page", canonical, value, settings.cache_ttl_seconds)
                    return result, value, False, None
                except AppError as exc:
                    return result, None, False, exc.message

            total = len(candidates)
            completed = 0
            tasks = [asyncio.create_task(fetch_one(result)) for result in candidates]
            try:
                for future in asyncio.as_completed(tasks):
                    if cancel and cancel.is_set():
                        break
                    result, page, cached, error = await future
                    completed += 1
                    pages_fetched += 1
                    yield {
                        "type": "status",
                        "stage": "reading",
                        "message": f"Reading {completed}/{total} pages...",
                        "completed": completed,
                        "total": total,
                        "round": round_number,
                    }
                    source_id = f"S{source_counter + 1}"
                    source_counter += 1
                    if error or page is None:
                        source = Source(
                            id=source_id,
                            run_id=run_id,
                            url=result.url,
                            canonical_url=result.url,
                            title=result.title,
                            domain=domain(result.url),
                            status="failed",
                            error=error,
                        )
                        registry.sources.append(source)
                        yield {"type": "source", "source": source.model_dump(mode="json")}
                        continue
                    if near_duplicate(page["text"], list(extracted_texts.values())):
                        registry.warnings.append(
                            f"Skipped near-duplicate content from {result.url}"
                        )
                        continue
                    source = Source(
                        id=source_id,
                        run_id=run_id,
                        url=page["url"],
                        canonical_url=canonicalize_url(page["url"]),
                        title=page["title"] or result.title,
                        domain=domain(page["url"]),
                        status="cached" if cached else "fetched",
                        published_at=page.get("published_at") or result.published_at,
                    )
                    registry.sources.append(source)
                    extracted_texts[source.id] = page["text"]
                    documents.append((source.id, page["text"]))
                    yield {"type": "source", "source": source.model_dump(mode="json")}
            finally:
                # as_completed does not cancel pending work when its consumer exits.
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

            if not documents or round_number >= budget.max_rounds or (cancel and cancel.is_set()):
                break
            yield {
                "type": "status",
                "stage": "reviewing",
                "message": "Checking for missing information...",
            }
            preliminary = select_passages(
                documents, question, queries, min(2500, settings.evidence_token_budget)
            )
            registry.passages = preliminary
            missing_queries, _ = await review_coverage(
                question, registry.evidence_prompt(), settings
            )
            missing_queries = [query for query in missing_queries if query not in queries][:2]
            if not missing_queries:
                break
            queries = missing_queries
            yield {
                "type": "queries",
                "queries": queries,
                "round": round_number + 1,
                "editable": False,
            }

        if cancel and cancel.is_set():
            await update_run(session, run_id, status="cancelled", warnings=registry.warnings)
            yield {"type": "done", "run_id": run_id, "status": "cancelled", "content": ""}
            return
        if not documents:
            message = "No readable evidence was retrieved. Check SearXNG, your filters, and page availability; no factual answer can be supported."
            registry.warnings.append(message)
            await update_run(
                session,
                run_id,
                status="no_evidence",
                sources=[s.model_dump(mode="json") for s in registry.sources],
                warnings=registry.warnings,
            )
            yield {
                "type": "no_evidence",
                "message": message,
                "sources": [s.model_dump(mode="json") for s in registry.sources],
            }
            yield {"type": "done", "run_id": run_id, "status": "no_evidence", "content": message}
            return

        yield {"type": "status", "stage": "selecting", "message": "Selecting relevant evidence..."}
        registry.passages = select_passages(
            documents,
            question,
            queries,
            settings.evidence_token_budget,
            max_per_source=4,
        )
        # Failed pages are never citation targets and need not clutter the response's source registry.
        yield {"type": "evidence", "count": len(registry.passages)}
        model = settings.research_model or settings.model
        if not model:
            raise AppError(
                "Select a research or chat model before generating an answer.",
                code="model_required",
            )
        yield {
            "type": "status",
            "stage": "synthesizing",
            "message": "Writing an evidence-based answer...",
        }
        answer = ""
        provider = get_provider(settings)
        async for token in provider.stream_chat(
            synthesis_messages(question, registry.evidence_prompt()),
            model,
            provider_options(settings),
            cancel,
        ):
            answer += token
            yield {"type": "delta", "run_id": run_id, "text": token}
        if cancel and cancel.is_set():
            status = "cancelled"
        else:
            status = "complete"
        registry.validate_answer(answer)
        if not registry.valid_ids:
            registry.warnings.append("No sources support a cited answer.")
        await update_run(
            session,
            run_id,
            answer=answer,
            status=status,
            sources=[s.model_dump(mode="json") for s in registry.sources],
            passages=[p.model_dump(mode="json") for p in registry.passages],
            warnings=registry.warnings,
        )
        yield {
            "type": "done",
            "run_id": run_id,
            "status": status,
            "content": answer,
            "sources": [s.model_dump(mode="json") for s in registry.sources],
            "passages": [p.model_dump(mode="json") for p in registry.passages],
            "warnings": registry.warnings,
        }
