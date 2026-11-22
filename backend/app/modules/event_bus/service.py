from app.common.service.base import ServiceBase
from app.database.core import SessionLocal
from app.exception import errors
from app.utils.datetime import now

from .models import STATUS_FAILED, STATUS_PENDING, EventOutbox


class EventOutboxService(ServiceBase[EventOutbox]):
    """Read model for the outbox plus the manual retry action."""

    def __init__(self) -> None:
        super().__init__(EventOutbox)

    async def retry(self, event_id: int) -> EventOutbox:
        """Put a failed event back in the queue.

        Args:
            event_id: Primary key of the outbox row.

        Returns:
            The updated row.

        Raises:
            NotFoundError: No such event.
            BadRequestError: The event is not in the ``failed`` state.
        """
        async with SessionLocal() as session:
            event = await session.get(EventOutbox, event_id)
            if event is None:
                raise errors.NotFoundError(msg="Event not found")
            if event.status != STATUS_FAILED:
                raise errors.BadRequestError(msg="Only failed events can be retried")
            event.status = STATUS_PENDING
            event.attempts = 0
            event.next_attempt_at = now()
            event.last_error = None
            session.add(event)
            await session.commit()
            return event
