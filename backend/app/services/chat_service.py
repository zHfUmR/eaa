import json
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


def decorate_answer(answer: str) -> tuple[str, list[dict]]:
    """工具分支可能直接返回 HTTP 节点 JSON，这里转成可读文案 + 工单操作卡片。"""
    try:
        payload = json.loads(answer)
    except (ValueError, TypeError):
        return answer, []
    if not isinstance(payload, dict) or not payload.get("ticket_no"):
        return answer, []

    ticket_no = payload["ticket_no"]
    status = payload.get("status", "open")
    title = payload.get("title")
    text = f"已为你创建工单 {ticket_no}，当前状态：{status}。"
    if title:
        text = f"已为你创建工单 {ticket_no}——{title}，当前状态：{status}。"
    return text, [{"type": "ticket_created", "ticket_no": ticket_no, "label": "查看工单"}]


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

    answer, actions = decorate_answer(clean_answer(result.answer))
    return ChatResponse(
        message_id=result.message_id,
        conversation_id=result.conversation_id,
        answer=answer,
        sources=[ChatSource(**item) for item in result.sources],
        actions=actions,
    )
