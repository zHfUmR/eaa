import hashlib
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models import ChatSession, User, can_view
from app.repositories.ticket_repo import TicketRepository
from app.schemas.ticket import TicketCreate
from app.schemas.tools import ToolCreateTicketRequest, ToolTicketDetail, ToolTicketResult
from app.services import ticket_service

router = APIRouter(prefix="/tools", tags=["tools"])


def verify_tool_key(x_tool_key: str = Header(default="", alias="X-Tool-Key")) -> None:
    """服务令牌鉴权。模型看不到这个令牌的使用者身份，身份只从会话映射里取。"""
    if not settings.tool_api_key or not secrets.compare_digest(x_tool_key, settings.tool_api_key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="工具令牌无效")


async def _resolve_user(db: AsyncSession, conversation_id: str) -> User:
    session = await db.scalar(
        select(ChatSession).where(ChatSession.dify_conversation_id == conversation_id)
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="会话不存在：请先在对话中发起请求，再调用工具",
        )
    user = await db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="用户不可用")
    return user


@router.post("/tickets", response_model=ToolTicketResult, status_code=status.HTTP_201_CREATED)
async def tool_create_ticket(
    payload: ToolCreateTicketRequest,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(verify_tool_key),
):
    """供 Dify HTTP 节点调用：创建工单。身份来自 conversation_id 映射，不信任模型参数。"""
    user = await _resolve_user(db, payload.conversation_id)
    # 同一会话里同样的标题只建一张单，避免模型重试或重复确认导致重复工单。
    idempotency_key = hashlib.sha256(
        f"{payload.conversation_id}:{payload.title}".encode()
    ).hexdigest()[:32]

    ticket, created = await ticket_service.create_ticket(
        db,
        user,
        TicketCreate(
            title=payload.title,
            description=payload.description,
            category=payload.category,
            priority=payload.priority,
        ),
        idempotency_key=idempotency_key,
    )
    return ToolTicketResult(
        ticket_no=ticket.ticket_no,
        title=ticket.title,
        status=ticket.status,
        priority=ticket.priority,
        created=created,
    )


@router.get("/tickets/{ticket_no}", response_model=ToolTicketDetail)
async def tool_get_ticket(
    ticket_no: str,
    conversation_id: str = Query(min_length=8, max_length=64),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(verify_tool_key),
):
    user = await _resolve_user(db, conversation_id)
    ticket = await TicketRepository(db).get_by_no(ticket_no, with_events=True)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工单不存在")
    if not can_view(ticket, user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该工单")

    return ToolTicketDetail(
        ticket_no=ticket.ticket_no,
        title=ticket.title,
        status=ticket.status,
        priority=ticket.priority,
        updated_at=ticket.updated_at.isoformat(),
        events=[
            {
                "type": event.event_type.value,
                "old": event.old_value,
                "new": event.new_value,
                "comment": event.comment,
                "at": event.created_at.isoformat(),
            }
            for event in ticket.events
        ],
    )
