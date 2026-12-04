from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.core.config import settings
from app.models import User
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(payload: ChatRequest, user: User = Depends(get_current_user)):
    """Phase 4 接入：FastAPI 校验身份后调用 Dify Workflow / Chat API。

    当前只保留稳定契约（请求/响应结构），不实现转发，避免客户端直接依赖 Dify。
    """
    if not settings.dify_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI 服务尚未接入：请在 Dify 创建应用并配置 DIFY_APP_API_KEY（Phase 4）",
        )
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Dify 网关待实现（Phase 4）",
    )
