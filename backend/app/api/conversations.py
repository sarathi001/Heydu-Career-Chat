"""Conversation list + load endpoints."""
from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.dependencies import get_conversation_store
from app.services.conversation_store import ConversationStore

router = APIRouter()


class ConversationOut(BaseModel):
    id: str
    student_id: str
    title: str
    created_at: str
    updated_at: str


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    created_at: str


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(
    student_id: str,
    store: ConversationStore = Depends(get_conversation_store),
):
    return [asdict(c) for c in store.list_conversations(student_id)]


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[MessageOut],
)
async def get_messages(
    conversation_id: str,
    student_id: str,  # passed as query param for access control
    store: ConversationStore = Depends(get_conversation_store),
):
    conv = store.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    if conv.student_id != student_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not your conversation")

    return [
        {"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at}
        for m in store.get_messages(conversation_id)
    ]