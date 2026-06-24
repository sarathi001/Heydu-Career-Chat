"""Settings loaded from environment variables / .env file."""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="CAREER_")

    anthropic_api_key: str | None = None
    claude_model: str = "claude-sonnet-4-6"
    claude_max_tokens: int = 1500
    claude_temperature: float = 0.3

    spacy_model: str = "en_core_web_sm"
    profile_file: str = "data/students.json"

    db_path: str = "data/careercompass.db"
    history_turns_sent_to_claude: int = 10  # cap on prior turns included in each Claude call

    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()