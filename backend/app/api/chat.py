"""Chat endpoint — orchestrates the full pipeline with conversation history."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.config import settings
from app.dependencies import (
    get_claude_client,
    get_conversation_store,
    get_enricher,
    get_profile_repo,
)
from app.services.claude_client import ClaudeClient
from app.services.conversation_store import ConversationStore
from app.services.defaults import resolve_defaults
from app.services.nlp_enricher import CareerNLPEnricher
from app.services.profile_loader import ProfileNotFoundError, StudentProfileRepository
from app.services.prompt_composer import compose
from app.services.prompt_logger import log_prompt

logger = logging.getLogger(__name__)
router = APIRouter()


class ChatRequest(BaseModel):
    student_id: str = Field(..., min_length=1, max_length=64)
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: str | None = None  # omit to start a new conversation


@router.post("/chat")
async def chat(
    req: ChatRequest,
    enricher: CareerNLPEnricher = Depends(get_enricher),
    profiles: StudentProfileRepository = Depends(get_profile_repo),
    store: ConversationStore = Depends(get_conversation_store),
    claude: ClaudeClient = Depends(get_claude_client),
) -> StreamingResponse:
    # 1. Validate student
    try:
        profile = profiles.get(req.student_id)
    except ProfileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Profile not found for student_id={req.student_id}",
        )

    # 2. Load or create the conversation
    if req.conversation_id:
        conv = store.get_conversation(req.conversation_id)
        if not conv:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
        if conv.student_id != req.student_id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not your conversation")
    else:
        conv = store.create_conversation(req.student_id, req.message)

    # 3. NLP enrichment of the NEW message only
    try:
        query = enricher.enrich(req.message)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))

    # 4. Load recent history (bounded — configurable in settings)
    history = store.get_messages(conv.id, limit=settings.history_turns_sent_to_claude)

    # 5. Resolve defaults with sticky logic across history
    defaults = resolve_defaults(query, history=history)

    # 6. Compose the prompt
    prompt = compose(query=query, profile=profile, defaults=defaults, history=history)
    log_prompt(
        student_id=req.student_id,
        conversation_id=conv.id,
        query=query,
        defaults=defaults,
        prompt=prompt,
    )

    # 7. Persist the user message BEFORE streaming, with extracted entities
    store.add_message(conv.id, "user", req.message, query.entities)
    store.touch_conversation(conv.id)

    logger.info(
        "chat: student=%s conv=%s intent=%s entities=%s history_turns=%d",
        req.student_id, conv.id, query.intent, query.entities, len(history),
    )

    # 8. Stream the answer; persist it on completion
    async def event_stream():
        meta = {
            "type": "meta",
            "conversation_id": conv.id,
            "conversation_title": conv.title,
            "intent": query.intent,
            "entities": query.entities,
            "defaults": {
                "location": defaults.location,
                "location_was_default": defaults.location_was_default,
                "location_from_history": defaults.location_from_history,
                "timeframe": defaults.timeframe,
                "timeframe_was_default": defaults.timeframe_was_default,
                "timeframe_from_history": defaults.timeframe_from_history,
            },
        }
        yield f"data: {json.dumps(meta)}\n\n"

        full_response = ""
        try:
            async for chunk in claude.stream(prompt.system, prompt.messages):
                full_response += chunk
                yield f"data: {json.dumps({'type': 'text', 'text': chunk})}\n\n"
        except Exception as exc:
            logger.exception("Streaming failed")
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
            return

        # Persist the assistant's response only on a clean completion
        if full_response.strip():
            store.add_message(conv.id, "assistant", full_response)
            store.touch_conversation(conv.id)

        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")