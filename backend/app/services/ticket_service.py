import secrets
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Ticket, TicketEvent, TicketEventType, TicketStatus, User
from app.repositories.ticket_repo import TicketRepository
from app.schemas.ticket import TicketCreate
from app.services.ticket_state import ensure_transition


def generate_ticket_no() -> str:
    """IT-20261204-A1B2C3。唯一索引兜底，冲突概率可忽略。"""
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return f"IT-{stamp}-{secrets.token_hex(3).upper()}"


async def create_ticket(
    db: AsyncSession,
    user: User,
    payload: TicketCreate,
    idempotency_key: str | None = None,
) -> tuple[Ticket, bool]:
    """返回 (ticket, created)。created=False 表示命中幂等键，复用已有工单。"""
    repo = TicketRepository(db)

    if idempotency_key:
        existing = await repo.get_by_idempotency_key(user.id, idempotency_key)
        if existing is not None:
            return existing, False

    ticket = Ticket(
        ticket_no=generate_ticket_no(),
        user_id=user.id,
        title=payload.title,
        description=payload.description,
        category=payload.category,
        priority=payload.priority,
        status=TicketStatus.OPEN,
        idempotency_key=idempotency_key,
    )
    db.add(ticket)

    try:
        await db.flush()
        db.add(
            TicketEvent(
                ticket_id=ticket.id,
                actor_id=user.id,
                event_type=TicketEventType.CREATED,
                new_value=TicketStatus.OPEN.value,
                comment="工单创建",
            )
        )
        await db.commit()
    except IntegrityError:
        # 并发下同一 Idempotency-Key 同时到达：回滚后复用已落库的那张工单。
        await db.rollback()
        if idempotency_key:
            existing = await repo.get_by_idempotency_key(user.id, idempotency_key)
            if existing is not None:
                return existing, False
        raise

    await db.refresh(ticket)
    return ticket, True


async def change_status(
    db: AsyncSession,
    ticket: Ticket,
    actor: User,
    new_status: TicketStatus,
    comment: str | None = None,
) -> Ticket:
    old_status = ticket.status
    ensure_transition(old_status, new_status)

    ticket.status = new_status
    db.add(
        TicketEvent(
            ticket_id=ticket.id,
            actor_id=actor.id,
            event_type=TicketEventType.STATUS_CHANGED,
            old_value=old_status.value,
            new_value=new_status.value,
            comment=comment,
        )
    )
    await db.commit()
    await db.refresh(ticket)
    return ticket
