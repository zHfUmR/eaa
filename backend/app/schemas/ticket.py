from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TicketEventType, TicketPriority, TicketStatus


class TicketCreate(BaseModel):
    title: str = Field(min_length=4, max_length=200)
    description: str = Field(min_length=1, max_length=5000)
    category: str = Field(default="other", max_length=50)
    priority: TicketPriority = TicketPriority.NORMAL


class TicketStatusUpdate(BaseModel):
    status: TicketStatus
    comment: str | None = Field(default=None, max_length=2000)


class TicketEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: TicketEventType
    old_value: str | None
    new_value: str | None
    comment: str | None
    created_at: datetime


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_no: str
    title: str
    description: str
    category: str
    priority: TicketPriority
    status: TicketStatus
    assignee_id: int | None
    created_at: datetime
    updated_at: datetime


class TicketDetailOut(TicketOut):
    events: list[TicketEventOut] = Field(default_factory=list)


class TicketListOut(BaseModel):
    items: list[TicketOut]
    total: int
    limit: int
    offset: int
