import pytest

from app.models.enums import TicketStatus
from app.services.ticket_state import TicketStateError, ensure_transition


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (TicketStatus.OPEN, TicketStatus.ASSIGNED),
        (TicketStatus.OPEN, TicketStatus.IN_PROGRESS),
        (TicketStatus.ASSIGNED, TicketStatus.IN_PROGRESS),
        (TicketStatus.IN_PROGRESS, TicketStatus.WAITING_USER),
        (TicketStatus.IN_PROGRESS, TicketStatus.RESOLVED),
        (TicketStatus.RESOLVED, TicketStatus.CLOSED),
        (TicketStatus.RESOLVED, TicketStatus.IN_PROGRESS),
    ],
)
def test_allowed_transitions(old: TicketStatus, new: TicketStatus) -> None:
    ensure_transition(old, new)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (TicketStatus.CLOSED, TicketStatus.OPEN),
        (TicketStatus.CANCELLED, TicketStatus.IN_PROGRESS),
        (TicketStatus.OPEN, TicketStatus.CLOSED),
        (TicketStatus.OPEN, TicketStatus.RESOLVED),
        (TicketStatus.OPEN, TicketStatus.OPEN),
    ],
)
def test_rejected_transitions(old: TicketStatus, new: TicketStatus) -> None:
    with pytest.raises(TicketStateError):
        ensure_transition(old, new)
