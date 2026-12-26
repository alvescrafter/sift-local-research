import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import AppError
from app.main import register_run, sse_response
from app.providers.context import prompt_messages, provider_options
from app.providers.factory import get_provider
from app.schemas import ChatRequest, Conversation, ConversationDetail, CreateConversation
from app.storage.db import get_session
from app.storage.repository import (
    add_message,
    create_conversation,
    delete_conversation,
    ensure_conversation,
    get_conversation,
    get_settings,
    list_conversations,
    update_message,
)

router = APIRouter()


@router.get("/conversations", response_model=list[Conversation])
async def conversations(session: AsyncSession = Depends(get_session)) -> list[Conversation]:
    return await list_conversations(session)


@router.post("/conversations", response_model=Conversation, status_code=201)
async def new_conversation(
    data: CreateConversation,
    session: AsyncSession = Depends(get_session),
) -> Conversation:
    return await create_conversation(session, data)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def conversation_detail(
    conversation_id: str,
    session: AsyncSession = Depends(get_session),
) -> ConversationDetail:
    result = await get_conversation(session, conversation_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return result


@router.delete("/conversations/{conversation_id}", status_code=204)
async def remove_conversation(
    conversation_id: str,
    session: AsyncSession = Depends(get_session),
) -> None:
    if not await delete_conversation(session, conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found")


@router.post("/chat", response_model=None)
async def chat(
    data: ChatRequest, session: AsyncSession = Depends(get_session)
) -> StreamingResponse:
    settings = await get_settings(session)
    provider_kind = data.provider or settings.provider
    model = (data.model or settings.model).strip()
    if not model:
        raise AppError("Select a model before sending a message.", code="model_required")
    conversation = await ensure_conversation(session, data.conversation_id, data.content, "chat")
    await add_message(session, conversation.id, "user", data.content)
    detail = await get_conversation(session, conversation.id)
    assert detail is not None
    assistant_id = str(uuid.uuid4())
    run_id = str(uuid.uuid4())
    cancel = register_run(run_id)

    async def stream() -> AsyncIterator[dict]:
        answer = ""
        await add_message(
            session,
            conversation.id,
            "assistant",
            "",
            provider_kind.value,
            model,
            run_id,
            assistant_id,
        )
        yield {
            "type": "run_start",
            "run_id": run_id,
            "conversation_id": conversation.id,
            "assistant_message_id": assistant_id,
        }
        try:
            provider = get_provider(settings, provider_kind)
            async for token in provider.stream_chat(
                prompt_messages(detail.messages, settings),
                model,
                provider_options(settings),
                cancel,
            ):
                if cancel.is_set():
                    break
                answer += token
                yield {"type": "delta", "run_id": run_id, "text": token}
            status = "cancelled" if cancel.is_set() else "complete"
        except AppError as exc:
            await update_message(session, assistant_id, answer)
            yield {"type": "error", "run_id": run_id, "message": exc.message, "code": exc.code}
            return
        await update_message(session, assistant_id, answer)
        yield {"type": "done", "run_id": run_id, "status": status, "content": answer}

    return await sse_response(stream(), run_id)
