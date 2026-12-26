from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import Passage, ResearchReport, Source
from app.storage.db import RunRow
from app.utils import utc_now


def report_model(row: RunRow) -> ResearchReport:
    return ResearchReport(
        id=row.id,
        conversation_id=row.conversation_id,
        question=row.question,
        answer=row.answer,
        mode=row.mode,
        status=row.status,
        queries=row.queries,
        sources=[Source.model_validate(s) for s in row.sources],
        passages=[Passage.model_validate(p) for p in row.passages],
        warnings=row.warnings,
        settings=row.settings,
        created_at=row.created_at,
        completed_at=row.completed_at,
    )


async def create_run(
    session: AsyncSession,
    run_id: str,
    conversation_id: str,
    question: str,
    mode: str,
    settings: dict,
) -> ResearchReport:
    row = RunRow(
        id=run_id,
        conversation_id=conversation_id,
        question=question,
        mode=mode,
        status="running",
        queries=[],
        sources=[],
        passages=[],
        warnings=[],
        settings=settings,
        created_at=utc_now(),
    )
    session.add(row)
    await session.commit()
    return report_model(row)


async def update_run(session: AsyncSession, run_id: str, **values: object) -> None:
    await session.execute(update(RunRow).where(RunRow.id == run_id).values(**values))
    await session.commit()


async def get_run(session: AsyncSession, run_id: str) -> ResearchReport | None:
    row = await session.get(RunRow, run_id)
    return report_model(row) if row else None


async def fail_run(run_id: str, message: str, answer: str = "") -> None:
    from app.storage.db import database

    async with database.session() as session:
        row = await session.get(RunRow, run_id)
        if row is None:
            return
        row.status = "error"
        row.answer = answer
        row.warnings = [*row.warnings, message]
        row.completed_at = utc_now()
        await session.commit()


async def interrupt_run(run_id: str) -> None:
    from app.storage.db import database

    async with database.session() as session:
        row = await session.get(RunRow, run_id)
        if row and row.status == "running":
            row.status = "interrupted"
            row.completed_at = utc_now()
            row.warnings = [*row.warnings, "The connection closed before the run completed."]
            await session.commit()


async def list_runs(session: AsyncSession, conversation_id: str) -> list[ResearchReport]:
    rows = await session.scalars(
        select(RunRow)
        .where(RunRow.conversation_id == conversation_id)
        .order_by(RunRow.created_at.desc())
    )
    return [report_model(row) for row in rows]
