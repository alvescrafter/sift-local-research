import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.errors import AppError
from app.providers.base import ChatProvider
from app.schemas import ModelInfo, ProviderHealth, ProviderKind


class OpenAICompatibleProvider(ChatProvider):
    def __init__(self, kind: ProviderKind, base_url: str, timeout: float = 30) -> None:
        super().__init__(base_url, timeout)
        self.kind = kind

    def _client(self, timeout: float | None = None) -> httpx.AsyncClient:
        seconds = timeout or self.timeout
        return httpx.AsyncClient(
            timeout=httpx.Timeout(seconds, connect=min(5, seconds)),
            headers={"Accept": "application/json"},
        )

    @staticmethod
    def _error_detail(response: httpx.Response) -> str:
        try:
            payload = response.json()
            error = payload.get("error", payload)
            if isinstance(error, dict):
                return str(error.get("message") or error.get("type") or response.status_code)
            return str(error)
        except (ValueError, AttributeError):
            return f"Provider returned HTTP {response.status_code}."

    async def list_models(self) -> list[ModelInfo]:
        try:
            async with self._client(10) as client:
                response = await client.get(f"{self.openai_url}/models")
                response.raise_for_status()
                payload = response.json()
            return [
                ModelInfo(id=item["id"], name=item["id"], provider=self.kind)
                for item in payload.get("data", [])
                if item.get("id")
            ]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise AppError(
                f"Could not list {self.kind.value} models. Check that the server is running at {self.base_url}.",
                status_code=503,
                code="provider_unavailable",
            ) from exc

    async def check_health(self) -> ProviderHealth:
        try:
            models = await self.list_models()
            detail = f"Connected. {len(models)} model{'s' if len(models) != 1 else ''} available."
            return ProviderHealth(
                provider=self.kind, available=True, base_url=self.base_url, detail=detail
            )
        except AppError as exc:
            return ProviderHealth(
                provider=self.kind, available=False, base_url=self.base_url, detail=exc.message
            )

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        model: str,
        options: dict[str, Any],
        cancel: asyncio.Event | None = None,
    ) -> AsyncIterator[str]:
        body = {
            "model": model,
            "messages": messages,
            "stream": True,
            "temperature": options.get("temperature", 0.2),
            "max_tokens": options.get("max_tokens", 1800),
            "stream_options": {"include_usage": True},
        }
        if options.get("disable_reasoning"):
            if self.kind == ProviderKind.OLLAMA:
                body["think"] = False
            else:
                body["reasoning"] = {"effort": "none", "exclude": True}
                body["reasoning_effort"] = "none"
        finish_reason = None
        try:
            async with self._client(max(self.timeout, 120)) as client:
                async with client.stream(
                    "POST", f"{self.openai_url}/chat/completions", json=body
                ) as response:
                    if response.status_code >= 400:
                        await response.aread()
                        detail = self._error_detail(response)
                        code = (
                            "model_unavailable"
                            if response.status_code in (400, 404)
                            else "provider_error"
                        )
                        raise AppError(f"{self.kind.value}: {detail}", status_code=503, code=code)
                    async for line in response.aiter_lines():
                        if cancel and cancel.is_set():
                            await response.aclose()
                            return
                        if not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if raw == "[DONE]":
                            break
                        try:
                            payload = json.loads(raw)
                            choices = payload.get("choices") or []
                            if choices:
                                delta = choices[0].get("delta", {})
                                content = delta.get("content")
                                finish_reason = choices[0].get("finish_reason") or finish_reason
                                if content:
                                    yield content
                        except (ValueError, KeyError, TypeError, IndexError):
                            # A provider keepalive or unknown event must not corrupt the answer.
                            continue
                    if finish_reason == "length":
                        raise AppError(
                            "The model reached its output limit. Increase the token limit or enable 'Disable reasoning' for a supported model.",
                            code="output_budget_exhausted",
                        )
        except AppError:
            raise
        except httpx.TimeoutException as exc:
            raise AppError(
                f"{self.kind.value} did not respond before the timeout.",
                status_code=504,
                code="provider_timeout",
            ) from exc
        except httpx.HTTPError as exc:
            raise AppError(
                f"Could not reach {self.kind.value} at {self.base_url}. Start the server and try again.",
                status_code=503,
                code="provider_unavailable",
            ) from exc


class LMStudioProvider(OpenAICompatibleProvider):
    def __init__(self, base_url: str, timeout: float = 30) -> None:
        super().__init__(ProviderKind.LMSTUDIO, base_url, timeout)


class OllamaProvider(OpenAICompatibleProvider):
    def __init__(self, base_url: str, timeout: float = 30) -> None:
        super().__init__(ProviderKind.OLLAMA, base_url, timeout)

    async def list_models(self) -> list[ModelInfo]:
        try:
            async with self._client(10) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                payload = response.json()
            return [
                ModelInfo(
                    id=item.get("name") or item["model"],
                    name=item.get("name") or item["model"],
                    provider=self.kind,
                    size=item.get("size"),
                )
                for item in payload.get("models", [])
                if item.get("name") or item.get("model")
            ]
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            # Older/minimal Ollama-compatible services may only expose OpenAI endpoints.
            return await super().list_models()
