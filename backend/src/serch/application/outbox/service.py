from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from serch.application.outbox.ports import JobQueue, OutboxUnitOfWork

CLAIM_DURATION = timedelta(seconds=30)
BATCH_SIZE = 100


@dataclass(frozen=True)
class OutboxService:
    """Moves jobs from the outbox to the queue. Several relays may do this at the same time."""

    unit_of_work: Callable[[], OutboxUnitOfWork]
    job_queue: JobQueue

    async def deliver_messages(self) -> int:
        """
        Add the jobs of the oldest messages to the queue, then delete these messages.

        A job is added again if its message could not be deleted. If the queue fails, the messages
        that are left can be delivered once their claim has run out.

        Returns:
            How many messages were delivered. Zero means that none is waiting.
        """

        async with self.unit_of_work() as uow:
            messages = await uow.outbox_repo.claim_messages(BATCH_SIZE, CLAIM_DURATION)
            await uow.commit()

        delivered_ids: list[UUID] = []

        try:
            for message in messages:
                await self.job_queue.enqueue(message.job)
                delivered_ids.append(message.id)
        finally:
            if delivered_ids:
                async with self.unit_of_work() as uow:
                    await uow.outbox_repo.delete_messages(delivered_ids)
                    await uow.commit()

        return len(delivered_ids)
