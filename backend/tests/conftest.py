import sys
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

sys.path.insert(0, str(Path(__file__).parents[1]))

from app.storage.db import Base, database  # noqa: E402


@pytest.fixture
async def db_session(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setattr("app.config.config.database_url", f"sqlite+aiosqlite:///{db_path}")
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    database.engine = engine
    database.sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with database.session() as session:
        yield session
    await database.disconnect()
