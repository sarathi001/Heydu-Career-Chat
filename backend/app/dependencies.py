"""FastAPI dependency providers. All are loaded once and cached."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException, status

from app.config import settings
from app.services.claude_client import ClaudeClient, ClaudeSettings
from app.services.conversation_store import ConversationStore
from app.services.nlp_enricher import CareerNLPEnricher
from app.services.profile_loader import StudentProfileRepository


@lru_cache(maxsize=1)
def get_enricher() -> CareerNLPEnricher:
    return CareerNLPEnricher(model_name=settings.spacy_model)


@lru_cache(maxsize=1)
def get_profile_repo() -> StudentProfileRepository:
    return StudentProfileRepository(source_path=Path(settings.profile_file))


@lru_cache(maxsize=1)
def get_conversation_store() -> ConversationStore:
    return ConversationStore(db_path=Path(settings.db_path))


@lru_cache(maxsize=1)
def get_claude_client() -> ClaudeClient:
    if not settings.anthropic_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Anthropic API key not configured.",
        )
    return ClaudeClient(
        settings=ClaudeSettings(
            api_key=settings.anthropic_api_key,
            model=settings.claude_model,
            max_tokens=settings.claude_max_tokens,
            temperature=settings.claude_temperature,
        )
    )