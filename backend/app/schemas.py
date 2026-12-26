from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class ProviderKind(StrEnum):
    OLLAMA = "ollama"
    LMSTUDIO = "lmstudio"


class ResearchMode(StrEnum):
    FAST = "fast"
    RESEARCH = "research"
    DEEP = "deep"


class Settings(BaseModel):
    provider: ProviderKind = ProviderKind.OLLAMA
    ollama_base_url: str = "http://127.0.0.1:11434"
    lmstudio_base_url: str = "http://127.0.0.1:1234"
    model: str = ""
    research_model: str = ""
    temperature: float = Field(default=0.2, ge=0, le=2)
    max_tokens: int = Field(default=1800, ge=64, le=16384)
    context_limit: int = Field(default=16384, ge=2048, le=262144)
    disable_reasoning: bool = False
    searxng_url: str = "http://127.0.0.1:8080"
    search_providers: list[str] = Field(default_factory=lambda: ["searxng"])
    research_mode: ResearchMode = ResearchMode.RESEARCH
    max_queries: int | None = Field(default=None, ge=1, le=12)
    max_pages: int | None = Field(default=None, ge=1, le=30)
    max_rounds: int | None = Field(default=None, ge=1, le=4)
    request_timeout: float = Field(default=25, ge=3, le=120)
    cache_ttl_seconds: int = Field(default=3600, ge=0, le=604800)
    include_domains: list[str] = Field(default_factory=list)
    exclude_domains: list[str] = Field(default_factory=list)
    date_from: str | None = None
    date_to: str | None = None
    evidence_token_budget: int = Field(default=7000, ge=500, le=30000)


class ModelInfo(BaseModel):
    id: str
    name: str
    provider: ProviderKind
    size: int | None = None


class ProviderHealth(BaseModel):
    provider: ProviderKind
    available: bool
    base_url: str
    detail: str


class Conversation(BaseModel):
    id: str
    title: str
    mode: Literal["chat", "research"] = "chat"
    created_at: str
    updated_at: str


class Message(BaseModel):
    id: str
    conversation_id: str
    role: Literal["user", "assistant"]
    content: str
    provider: ProviderKind | None = None
    model: str | None = None
    run_id: str | None = None
    created_at: str


class ConversationDetail(Conversation):
    messages: list[Message] = Field(default_factory=list)


class CreateConversation(BaseModel):
    title: str = "New conversation"
    mode: Literal["chat", "research"] = "chat"


class ChatRequest(BaseModel):
    conversation_id: str | None = None
    content: str = Field(min_length=1, max_length=30000)
    provider: ProviderKind | None = None
    model: str | None = None


class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str = ""
    provider: str = "searxng"
    position: int = 0
    query: str = ""
    published_at: str | None = None
    score: float = 0


class Source(BaseModel):
    id: str
    run_id: str
    url: str
    canonical_url: str
    title: str
    domain: str
    status: Literal["fetched", "failed", "cached"] = "fetched"
    error: str | None = None
    published_at: str | None = None


class Passage(BaseModel):
    id: str
    source_id: str
    text: str
    position: int
    score: float = 0


class ResearchRequest(BaseModel):
    conversation_id: str | None = None
    question: str = Field(min_length=1, max_length=20000)
    queries: list[str] | None = Field(default=None, max_length=12)
    mode: ResearchMode | None = None
    refresh_cache: bool = False


class ResearchPlan(BaseModel):
    question: str = Field(min_length=1, max_length=20000)
    mode: ResearchMode | None = None


class PlanResponse(BaseModel):
    queries: list[str]
    mode: ResearchMode
    max_pages: int
    max_rounds: int
    planning_notice: str | None = None


class ResearchReport(BaseModel):
    id: str
    conversation_id: str
    question: str
    answer: str
    mode: ResearchMode
    status: str
    queries: list[str]
    sources: list[Source]
    passages: list[Passage]
    warnings: list[str]
    settings: dict
    created_at: str
    completed_at: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
