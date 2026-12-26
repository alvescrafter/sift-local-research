from app.providers.base import ChatProvider
from app.providers.openai import LMStudioProvider, OllamaProvider
from app.schemas import ProviderKind, Settings


def get_provider(settings: Settings, kind: ProviderKind | None = None) -> ChatProvider:
    selected = kind or settings.provider
    if selected == ProviderKind.OLLAMA:
        return OllamaProvider(settings.ollama_base_url, settings.request_timeout)
    return LMStudioProvider(settings.lmstudio_base_url, settings.request_timeout)
