from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AICallLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    conversation_id: str | None
    workflow_run_id: str | None
    status: str
    latency_ms: int | None
    created_at: datetime
