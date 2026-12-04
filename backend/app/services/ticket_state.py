from app.models.enums import TicketStatus

# 状态机是业务规则，只能由后端决定；模型/客户端只能提交“希望的目标状态”。
ALLOWED_TRANSITIONS: dict[TicketStatus, frozenset[TicketStatus]] = {
    TicketStatus.OPEN: frozenset(
        {TicketStatus.ASSIGNED, TicketStatus.IN_PROGRESS, TicketStatus.CANCELLED}
    ),
    TicketStatus.ASSIGNED: frozenset(
        {TicketStatus.IN_PROGRESS, TicketStatus.WAITING_USER, TicketStatus.CANCELLED}
    ),
    TicketStatus.IN_PROGRESS: frozenset(
        {TicketStatus.WAITING_USER, TicketStatus.RESOLVED, TicketStatus.CANCELLED}
    ),
    TicketStatus.WAITING_USER: frozenset(
        {TicketStatus.IN_PROGRESS, TicketStatus.RESOLVED, TicketStatus.CANCELLED}
    ),
    TicketStatus.RESOLVED: frozenset({TicketStatus.CLOSED, TicketStatus.IN_PROGRESS}),
    TicketStatus.CLOSED: frozenset(),
    TicketStatus.CANCELLED: frozenset(),
}


class TicketStateError(ValueError):
    def __init__(self, old: TicketStatus, new: TicketStatus) -> None:
        self.old = old
        self.new = new
        super().__init__(f"不允许的状态迁移: {old.value} -> {new.value}")


def ensure_transition(old: TicketStatus, new: TicketStatus) -> None:
    if old == new:
        raise TicketStateError(old, new)
    if new not in ALLOWED_TRANSITIONS[old]:
        raise TicketStateError(old, new)
