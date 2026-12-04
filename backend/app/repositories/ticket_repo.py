from collections.abc import Sequence

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Ticket, TicketStatus


class TicketRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_no(self, ticket_no: str, *, with_events: bool = False) -> Ticket | None:
        stmt = select(Ticket).where(Ticket.ticket_no == ticket_no)
        if with_events:
            stmt = stmt.options(selectinload(Ticket.events))
        return await self.session.scalar(stmt)

    async def get_by_idempotency_key(self, user_id: int, key: str) -> Ticket | None:
        stmt = select(Ticket).where(Ticket.user_id == user_id, Ticket.idempotency_key == key)
        return await self.session.scalar(stmt)

    async def list_tickets(
        self,
        where: ColumnElement[bool] | None = None,
        *,
        status: TicketStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[Ticket], int]:
        conditions: list[ColumnElement[bool]] = []
        if where is not None:
            conditions.append(where)
        if status is not None:
            conditions.append(Ticket.status == status)

        count_stmt = select(func.count()).select_from(Ticket)
        list_stmt = select(Ticket)
        for condition in conditions:
            count_stmt = count_stmt.where(condition)
            list_stmt = list_stmt.where(condition)

        total = await self.session.scalar(count_stmt) or 0
        rows = await self.session.scalars(
            list_stmt.order_by(Ticket.created_at.desc()).limit(limit).offset(offset)
        )
        return rows.all(), total
