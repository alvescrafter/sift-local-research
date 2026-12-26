import httpx
import pytest

from app.errors import AppError
from app.providers.openai import LMStudioProvider, OllamaProvider
from app.schemas import ProviderKind


@pytest.mark.respx(base_url="http://127.0.0.1:1234")
async def test_lmstudio_lists_models(respx_mock):
    respx_mock.get("/v1/models").respond(json={"data": [{"id": "qwen-9b"}]})
    models = await LMStudioProvider("http://127.0.0.1:1234").list_models()
    assert models[0].id == "qwen-9b"
    assert models[0].provider == ProviderKind.LMSTUDIO


@pytest.mark.respx(base_url="http://127.0.0.1:11434")
async def test_ollama_native_model_listing(respx_mock):
    respx_mock.get("/api/tags").respond(json={"models": [{"name": "qwen3:8b", "size": 5000}]})
    models = await OllamaProvider("http://127.0.0.1:11434").list_models()
    assert models[0].id == "qwen3:8b"
    assert models[0].size == 5000


@pytest.mark.respx(base_url="http://127.0.0.1:1234")
async def test_openai_stream_and_error(respx_mock):
    body = 'data: {"choices":[{"delta":{"content":"Hello"}}]}\n\ndata: {"choices":[{"delta":{"content":" world"}}]}\n\ndata: [DONE]\n\n'
    respx_mock.post("/v1/chat/completions").mock(
        return_value=httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})
    )
    provider = LMStudioProvider("http://127.0.0.1:1234")
    tokens = [
        token
        async for token in provider.stream_chat([{"role": "user", "content": "Hi"}], "test", {})
    ]
    assert tokens == ["Hello", " world"]


@pytest.mark.respx(base_url="http://127.0.0.1:1234")
async def test_missing_model_is_actionable(respx_mock):
    respx_mock.post("/v1/chat/completions").respond(
        404, json={"error": {"message": "model not found"}}
    )
    provider = LMStudioProvider("http://127.0.0.1:1234")
    with pytest.raises(AppError) as error:
        async for _ in provider.stream_chat([], "missing", {}):
            pass
    assert error.value.code == "model_unavailable"
    assert "model not found" in error.value.message


@pytest.mark.respx(base_url="http://127.0.0.1:1234")
async def test_reasoning_suppression_and_empty_budget_are_explicit(respx_mock):
    body = 'data: {"choices":[{"delta":{"reasoning":"Thinking"},"finish_reason":"length"}]}\n\ndata: [DONE]\n\n'
    route = respx_mock.post("/v1/chat/completions").mock(
        return_value=httpx.Response(200, text=body)
    )
    provider = LMStudioProvider("http://127.0.0.1:1234")
    with pytest.raises(AppError) as error:
        async for _ in provider.stream_chat([], "test", {"disable_reasoning": True}):
            pass
    assert error.value.code == "output_budget_exhausted"
    assert b'"reasoning_effort":"none"' in route.calls[0].request.read()
