from uuid import uuid4

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import Conversation, ConversationDetail, CreateConversation, Message, Settings
from app.storage.db import ConversationRow, MessageRow, SettingsRow
from app.utils import utc_now


def conversation_model(row: ConversationRow) -> Conversation:
    return Conversation(
        id=row.id,
        title=row.title,
        mode=row.mode,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def message_model(row: MessageRow) -> Message:
    return Message(
        id=row.id,
        conversation_id=row.conversation_id,
        role=row.role,
        content=row.content,
        provider=row.provider,
        model=row.model,
        run_id=row.run_id,
        created_at=row.created_at,
    )


async def list_conversations(session: AsyncSession) -> list[Conversation]:
    rows = await session.scalars(
        select(ConversationRow).order_by(ConversationRow.updated_at.desc())
    )
    return [conversation_model(row) for row in rows]


async def get_conversation(
    session: AsyncSession, conversation_id: str
) -> ConversationDetail | None:
    row = await session.get(ConversationRow, conversation_id)
    if row is None:
        return None
    messages = await session.scalars(
        select(MessageRow)
        .where(MessageRow.conversation_id == conversation_id)
        .order_by(MessageRow.created_at)
    )
    return ConversationDetail(
        **conversation_model(row).model_dump(), messages=[message_model(m) for m in messages]
    )


async def create_conversation(session: AsyncSession, data: CreateConversation) -> Conversation:
    now = utc_now()
    row = ConversationRow(
        id=str(uuid4()), title=data.title[:200], mode=data.mode, created_at=now, updated_at=now
    )
    session.add(row)
    await session.commit()
    return conversation_model(row)


async def ensure_conversation(
    session: AsyncSession, conversation_id: str | None, content: str, mode: str
) -> Conversation:
    if conversation_id:
        result = await get_conversation(session, conversation_id)
        if result:
            return Conversation(**result.model_dump(exclude={"messages"}))
        from app.errors import AppError

        raise AppError(
            "Conversation not found. Start a new conversation.",
            status_code=404,
            code="conversation_not_found",
        )
    return await create_conversation(
        session, CreateConversation(title=content.strip()[:80], mode=mode)
    )


async def delete_conversation(session: AsyncSession, conversation_id: str) -> bool:
    result = await session.execute(
        delete(ConversationRow).where(ConversationRow.id == conversation_id)
    )
    await session.commit()
    return bool(result.rowcount)


async def add_message(
    session: AsyncSession,
    conversation_id: str,
    role: str,
    content: str,
    provider: str | None = None,
    model: str | None = None,
    run_id: str | None = None,
    message_id: str | None = None,
) -> Message:
    now = utc_now()
    row = MessageRow(
        id=message_id or str(uuid4()),
        conversation_id=conversation_id,
        role=role,
        content=content,
        provider=provider,
        model=model,
        run_id=run_id,
        created_at=now,
    )
    session.add(row)
    await session.execute(
        update(ConversationRow).where(ConversationRow.id == conversation_id).values(updated_at=now)
    )
    await session.commit()
    return message_model(row)


async def update_message(session: AsyncSession, message_id: str, content: str) -> None:
    await session.execute(
        update(MessageRow).where(MessageRow.id == message_id).values(content=content)
    )
    await session.commit()


async def get_settings(session: AsyncSession) -> Settings:
    row = await session.get(SettingsRow, 1)
    return Settings.model_validate(row.values if row else {})


async def save_settings(session: AsyncSession, settings: Settings) -> Settings:
    row = await session.get(SettingsRow, 1)
    if row is None:
        row = SettingsRow(id=1, values=settings.model_dump(mode="json"))
        session.add(row)
    else:
        row.values = settings.model_dump(mode="json")
    await session.commit()
    return settings
