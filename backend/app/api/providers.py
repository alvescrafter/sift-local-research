from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.providers.factory import get_provider
from app.schemas import ModelInfo, ProviderHealth, ProviderKind
from app.storage.db import get_session
from app.storage.repository import get_settings

router = APIRouter()


@router.get("/providers/{kind}/health", response_model=ProviderHealth)
async def provider_health(
    kind: ProviderKind, session: AsyncSession = Depends(get_session)
) -> ProviderHealth:
    settings = await get_settings(session)
    return await get_provider(settings, kind).check_health()


@router.get("/providers/{kind}/models", response_model=list[ModelInfo])
async def provider_models(
    kind: ProviderKind, session: AsyncSession = Depends(get_session)
) -> list[ModelInfo]:
    settings = await get_settings(session)
    return await get_provider(settings, kind).list_models()
