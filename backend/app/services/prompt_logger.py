"""Append every optimized prompt to a JSONL file for inspection."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from app.services.defaults import AppliedDefaults
from app.services.nlp_enricher import EnrichedQuery
from app.services.prompt_composer import ComposedPrompt

logger = logging.getLogger(__name__)

_LOG_PATH = Path("logs/prompts.jsonl")


def log_prompt(
    *,
    student_id: str,
    conversation_id: str,
    query: EnrichedQuery,
    defaults: AppliedDefaults,
    prompt: ComposedPrompt,
) -> None:
    try:
        _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "student_id": student_id,
            "conversation_id": conversation_id,
            "original_message": query.original,
            "normalized_message": query.normalized,
            "intent": query.intent,
            "entities": query.entities,
            "location": defaults.location,
            "location_was_default": defaults.location_was_default,
            "location_from_history": defaults.location_from_history,
            "timeframe": defaults.timeframe,
            "timeframe_was_default": defaults.timeframe_was_default,
            "timeframe_from_history": defaults.timeframe_from_history,
            "system_prompt": prompt.system,
            "messages": prompt.messages,
            "history_turns": len(prompt.messages) - 1,
        }
        with _LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        logger.exception("Failed to write prompt log (continuing anyway)")