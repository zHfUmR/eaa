import re
import time

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.dify import DifyClient, DifyError
from app.models import AICallLog, ChatSession, User
from app.schemas.chat import ChatRequest, ChatResponse, ChatSource

# DeepSeek 推理模型会把思考过程塞进 answer，展示前要剥掉。
_THINK_RE = re.compile(r"<think>.*?</think>", re.S)
_REASONING_MARKER = "<!--dify-deepseek-reasoning-->"


def clean_answer(text: str) -> str:
    text = _THINK_RE.sub("", text)
    text = text.replace(_REASONING_MARKER, "")
    return text.strip()


async def _write_log(
    db: AsyncSession,
    user: User,
    conversation_id: str | None,
    workflow_run_id: str | None,
    result_status: str,
    started_at: float,
) -> None:
    db.add(
        AICallLog(
            user_id=user.id,
            conversation_id=conversation_id or None,
            workflow_run_id=workflow_run_id,
            status=result_status,
            latency_ms=int((time.perf_counter() - started_at) * 1000),
        )
    )
    await db.commit()


async def handle_chat(db: AsyncSession, user: User, payload: ChatRequest) -> ChatResponse:
    session: ChatSession | None = None
    if payload.conversation_id:
        session = await db.scalar(
            select(ChatSession).where(ChatSession.dify_conversation_id == payload.conversation_id)
        )
        # 会话必须属于当前用户，否则按不存在处理，避免泄露会话是否存在。
        if session is None or session.user_id != user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")

    started_at = time.perf_counter()
    client = DifyClient()
    try:
        result = await client.chat(
            query=payload.message,
            user_id=str(user.id),
            conversation_id=payload.conversation_id,
        )
    except DifyError:
        await _write_log(db, user, payload.conversation_id, None, "error", started_at)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI 服务暂时不可用，请稍后重试或提交工单",
        ) from None

    if session is None and result.conversation_id:
        db.add(ChatSession(user_id=user.id, dify_conversation_id=result.conversation_id))

    await _write_log(db, user, result.conversation_id, result.workflow_run_id, "ok", started_at)

    return ChatResponse(
        message_id=result.message_id,
        conversation_id=result.conversation_id,
        answer=clean_answer(result.answer),
        sources=[ChatSource(**item) for item in result.sources],
        actions=[],
    )
