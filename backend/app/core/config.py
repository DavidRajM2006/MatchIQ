"""Application settings, read from environment variables (and backend/.env if present).

Nothing secret is hard-coded here: DATABASE_URL has no default, so the app refuses
to start if it is missing instead of silently connecting somewhere unexpected.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: str = Field(min_length=1)
    # Comma-separated, e.g. "http://localhost:5173,https://matchiq.example"
    cors_origins: str = "http://localhost:5173"
    # Trained prediction models (created by `python -m app.cricket.ml`; not committed).
    model_dir: Path = Path(__file__).resolve().parents[2] / "models"

    # Football event explorer: every event's StatsBomb fields and 360 frames. Fine for
    # personal use; turn it off on a public server, where it would let anyone copy the
    # dataset (the StatsBomb user agreement forbids redistribution).
    football_event_explorer: bool = True

    # AI assistant (Claude API). Credentials: `ant auth login` on this machine, or an API key
    # here / in the environment (the usual choice on a server). Never commit a key.
    assistant_enabled: bool = True
    anthropic_api_key: SecretStr | None = None
    assistant_model: str = "claude-opus-5-5"
    assistant_effort: Literal["low", "medium", "high"] = "medium"
    assistant_max_steps: int = Field(8, ge=1, le=20)  # Claude calls per question
    assistant_requests_per_hour: int = Field(30, ge=1)  # per visitor (IP address)

    # Live scores (Highlightly). No key: the live pages say they are not set up.
    highlightly_api_key: SecretStr | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # values come from the environment
