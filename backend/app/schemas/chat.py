from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ChatSessionCreate(BaseModel):
    tenant_slug: str = Field(min_length=1, max_length=128)
    channel: str = "web"


class ChatSessionResponse(BaseModel):
    session_id: UUID
    session_token: str
    tenant_name: str


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class MessageRead(BaseModel):
    id: UUID
    role: str
    content: str
    model: str | None
    created_at: datetime
    retrieved_chunks: list[UUID] = Field(default_factory=list)


class ConversationRead(BaseModel):
    id: UUID
    tenant_id: UUID
    channel: str
    status: str
    started_at: datetime
    ended_at: datetime | None
    preferences: dict[str, Any]
    summary: str | None
    message_count: int = 0


class ConversationDetail(ConversationRead):
    messages: list[MessageRead]
