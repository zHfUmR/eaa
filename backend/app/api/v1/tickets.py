from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models import Ticket, TicketStatus, User, UserRole, can_view
from app.repositories.ticket_repo import TicketRepository
from app.schemas.ticket import (
    TicketCreate,
    TicketDetailOut,
    TicketListOut,
    TicketOut,
    TicketStatusUpdate,
)
from app.services import ticket_service
from app.services.ticket_state import TicketStateError

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.post("", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    payload: TicketCreate,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=64),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ticket, created = await ticket_service.create_ticket(db, user, payload, idempotency_key)
    if not created:
        # 幂等重放：同样的请求不产生第二张工单。
        response.status_code = status.HTTP_200_OK
    return ticket


@router.get("", response_model=TicketListOut)
async def list_tickets(
    status_filter: TicketStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if user.role == UserRole.ADMIN:
        where = None
    elif user.role == UserRole.IT_SUPPORT:
        where = or_(Ticket.user_id == user.id, Ticket.assignee_id == user.id)
    else:
        where = Ticket.user_id == user.id

    items, total = await TicketRepository(db).list_tickets(
        where, status=status_filter, limit=limit, offset=offset
    )
    return TicketListOut(items=list(items), total=total, limit=limit, offset=offset)


@router.get("/{ticket_no}", response_model=TicketDetailOut)
async def get_ticket(
    ticket_no: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ticket = await TicketRepository(db).get_by_no(ticket_no, with_events=True)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工单不存在")
    if not can_view(ticket, user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该工单")
    return ticket


@router.patch("/{ticket_no}/status", response_model=TicketDetailOut)
async def update_ticket_status(
    ticket_no: str,
    payload: TicketStatusUpdate,
    user: User = Depends(require_roles(UserRole.IT_SUPPORT, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    repo = TicketRepository(db)
    ticket = await repo.get_by_no(ticket_no, with_events=True)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="工单不存在")

    # 权限在服务端判断，不能依赖 Flutter 隐藏按钮。
    if user.role == UserRole.IT_SUPPORT:
        if ticket.assignee_id is None:
            # 支持人员认领未分派工单，避免 MVP 阶段缺少分派接口时流程断掉。
            ticket.assignee_id = user.id
        elif ticket.assignee_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="只有当前处理人可以更新该工单"
            )

    try:
        await ticket_service.change_status(db, ticket, user, payload.status, payload.comment)
    except TicketStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    refreshed = await repo.get_by_no(ticket_no, with_events=True)
    return refreshed
