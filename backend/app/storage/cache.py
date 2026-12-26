import hashlib
import time

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.storage.db import CacheRow, database
from app.utils import utc_now


def cache_key(kind: str, value: str) -> str:
    return hashlib.sha256(f"{kind}:{value}".encode()).hexdigest()


async def get_cache(session: AsyncSession, kind: str, value: str) -> dict | list | None:
    key = cache_key(kind, value)
    # Concurrent research fetches cannot share an AsyncSession.
    async with database.session() as local_session:
        row = await local_session.get(CacheRow, key)
        if row is None:
            return None
        if row.expires_at <= time.time():
            await local_session.delete(row)
            await local_session.commit()
            return None
        return row.value


async def set_cache(
    session: AsyncSession, kind: str, value: str, result: dict | list, ttl: int
) -> None:
    if ttl <= 0:
        return
    key = cache_key(kind, value)
    async with database.session() as local_session:
        row = await local_session.get(CacheRow, key)
        if row is None:
            row = CacheRow(key=key, kind=kind)
            local_session.add(row)
        row.value = result
        row.created_at = utc_now()
        row.expires_at = time.time() + ttl
        await local_session.commit()


async def clear_cache(session: AsyncSession) -> None:
    await session.execute(delete(CacheRow))
    await session.commit()
