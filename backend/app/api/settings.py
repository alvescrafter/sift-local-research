from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import Settings
from app.storage.cache import clear_cache
from app.storage.db import get_session
from app.storage.repository import get_settings, save_settings

router = APIRouter()


@router.get("/settings", response_model=Settings)
async def read_settings(session: AsyncSession = Depends(get_session)) -> Settings:
    return await get_settings(session)


@router.put("/settings", response_model=Settings)
async def update_settings(
    settings: Settings, session: AsyncSession = Depends(get_session)
) -> Settings:
    return await save_settings(session, settings)


@router.delete("/cache", status_code=204)
async def delete_cache(session: AsyncSession = Depends(get_session)) -> None:
    await clear_cache(session)
