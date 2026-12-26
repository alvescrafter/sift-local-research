from app.schemas import CreateConversation, Settings
from app.storage.repository import (
    add_message,
    create_conversation,
    get_conversation,
    get_settings,
    save_settings,
)
from app.storage.research import create_run, get_run, update_run


async def test_persistent_conversation_and_settings(db_session):
    conversation = await create_conversation(db_session, CreateConversation(title="Saved chat"))
    await add_message(db_session, conversation.id, "user", "Remember this")
    saved = await save_settings(db_session, Settings(model="local-9b", research_mode="deep"))
    assert saved.model == "local-9b"
    assert (await get_settings(db_session)).research_mode == "deep"
    detail = await get_conversation(db_session, conversation.id)
    assert detail is not None
    assert detail.messages[0].content == "Remember this"


async def test_report_keeps_exact_evidence_after_cache_changes(db_session):
    conversation = await create_conversation(
        db_session, CreateConversation(title="Research", mode="research")
    )
    await create_run(
        db_session, "run-1", conversation.id, "Question", "research", {"model": "test"}
    )
    passages = [
        {"id": "S1-p1", "source_id": "S1", "text": "Exact evidence", "position": 0, "score": 1}
    ]
    await update_run(
        db_session, "run-1", answer="Answer [S1]", status="complete", passages=passages
    )
    report = await get_run(db_session, "run-1")
    assert report is not None
    assert report.answer == "Answer [S1]"
    assert report.passages[0].text == "Exact evidence"
