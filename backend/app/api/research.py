import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import register_run, sse_response
from app.research.export import export_markdown
from app.research.planner import budget_for, generate_plan
from app.research.service import ResearchService, run_with_deadline
from app.schemas import PlanResponse, ResearchPlan, ResearchReport, ResearchRequest, Settings
from app.search.factory import configured_search_providers
from app.storage.db import get_session
from app.storage.repository import add_message, ensure_conversation, get_settings
from app.storage.research import create_run, get_run, list_runs, update_run
from app.utils import utc_now

router = APIRouter()


def research_service(settings: Settings) -> ResearchService:
    return ResearchService(configured_search_providers(settings.search_providers))


@router.post("/research/plan", response_model=PlanResponse)
async def plan(data: ResearchPlan, session: AsyncSession = Depends(get_session)) -> PlanResponse:
    settings = await get_settings(session)
    mode = data.mode or settings.research_mode
    queries, notice = await generate_plan(data.question, settings, mode)
    budget = budget_for(settings, mode)
    return PlanResponse(
        queries=queries,
        mode=mode,
        max_pages=budget.max_pages,
        max_rounds=budget.max_rounds,
        planning_notice=notice,
    )


@router.post("/research", response_model=None)
async def research(
    data: ResearchRequest, session: AsyncSession = Depends(get_session)
) -> StreamingResponse:
    settings = await get_settings(session)
    mode = data.mode or settings.research_mode
    if data.queries is not None:
        data.queries = list(dict.fromkeys(query.strip() for query in data.queries if query.strip()))
    conversation = await ensure_conversation(
        session, data.conversation_id, data.question, "research"
    )
    await add_message(session, conversation.id, "user", data.question)
    run_id = str(uuid.uuid4())
    assistant_id = str(uuid.uuid4())
    cancel = register_run(run_id)
    await create_run(
        session,
        run_id,
        conversation.id,
        data.question,
        mode.value,
        settings.model_dump(mode="json"),
    )

    async def stream() -> AsyncIterator[dict]:
        yield {
            "type": "run_start",
            "run_id": run_id,
            "conversation_id": conversation.id,
            "assistant_message_id": assistant_id,
        }
        service = research_service(settings)
        events = run_with_deadline(
            service.run(
                session,
                run_id,
                data.question,
                settings,
                mode,
                data.queries,
                data.refresh_cache,
                cancel,
            ),
            cancel,
            max(30, settings.request_timeout * 12),
        )
        async for event in events:
            yield event
            if event["type"] == "done":
                await update_run(session, run_id, completed_at=utc_now())
                await add_message(
                    session,
                    conversation.id,
                    "assistant",
                    event.get("content", ""),
                    settings.provider.value,
                    settings.research_model or settings.model,
                    run_id,
                    assistant_id,
                )

    return await sse_response(stream(), run_id)


@router.get("/research/{run_id}", response_model=ResearchReport)
async def research_report(
    run_id: str, session: AsyncSession = Depends(get_session)
) -> ResearchReport:
    report = await get_run(session, run_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Research report not found")
    return report


@router.get("/conversations/{conversation_id}/research", response_model=list[ResearchReport])
async def conversation_reports(
    conversation_id: str,
    session: AsyncSession = Depends(get_session),
) -> list[ResearchReport]:
    return await list_runs(session, conversation_id)


@router.get("/research/{run_id}/export.md")
async def export_report(
    run_id: str, session: AsyncSession = Depends(get_session)
) -> PlainTextResponse:
    report = await get_run(session, run_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Research report not found")
    return PlainTextResponse(
        export_markdown(report),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="research-{run_id}.md"'},
    )
