from datetime import UTC, datetime

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = Field(default=None, max_length=64)


class ChatSource(BaseModel):
    title: str
    section: str | None = None
    score: float | None = None
    snippet: str | None = None


class ChatAction(BaseModel):
    type: str
    ticket_no: str | None = None
    label: str | None = None


class ChatResponse(BaseModel):
    message_id: str
    conversation_id: str
    answer: str
    sources: list[ChatSource] = Field(default_factory=list)
    actions: list[ChatAction] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
