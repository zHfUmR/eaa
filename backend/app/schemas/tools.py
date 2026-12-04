from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TicketPriority, TicketStatus


class ToolCreateTicketRequest(BaseModel):
    """Dify HTTP 节点调用。conversation_id 由 Workflow 的系统变量传入，
    后端据此解析真实用户，绝不信任模型自带的 user_id。"""

    conversation_id: str | None = Field(default=None, max_length=64)
    title: str = Field(min_length=4, max_length=200)
    description: str = Field(min_length=1, max_length=5000)
    category: str = Field(default="other", max_length=50)
    priority: TicketPriority = TicketPriority.NORMAL


class ToolTicketResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ticket_no: str
    title: str
    status: TicketStatus
    priority: TicketPriority
    created: bool = False


class ToolTicketDetail(ToolTicketResult):
    updated_at: str
    events: list[dict] = Field(default_factory=list)
