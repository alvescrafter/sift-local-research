import asyncio
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from app.schemas import ModelInfo, ProviderHealth, ProviderKind


class ChatProvider(ABC):
    kind: ProviderKind

    def __init__(self, base_url: str, timeout: float = 30) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    @property
    def openai_url(self) -> str:
        return self.base_url if self.base_url.endswith("/v1") else f"{self.base_url}/v1"

    @abstractmethod
    async def list_models(self) -> list[ModelInfo]:
        pass

    @abstractmethod
    async def check_health(self) -> ProviderHealth:
        pass

    @abstractmethod
    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        model: str,
        options: dict,
        cancel: asyncio.Event | None = None,
    ) -> AsyncIterator[str]:
        pass

    async def cancel_generation(self, cancel: asyncio.Event) -> None:
        cancel.set()
