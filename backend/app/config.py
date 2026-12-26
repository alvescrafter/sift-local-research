from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./data/research_chat.db"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    frontend_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    brave_api_key: str = ""
    tavily_api_key: str = ""
    exa_api_key: str = ""

    @property
    def origins(self) -> list[str]:
        return [item.strip() for item in self.frontend_origins.split(",") if item.strip()]

    def prepare(self) -> None:
        if self.database_url.startswith("sqlite+aiosqlite:///./"):
            Path(self.database_url.removeprefix("sqlite+aiosqlite:///./")).parent.mkdir(
                parents=True, exist_ok=True
            )


config = AppConfig()
