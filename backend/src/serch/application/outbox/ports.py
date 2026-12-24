from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID


@dataclass(frozen=True)
class ResearchJob:
    """A job in which a worker claims a run and works on it until it ends."""

    run_id: UUID


@dataclass(frozen=True)
class OutboxMessage:
    """A stored job that is not known to be in the queue yet."""

    id: UUID
    job: ResearchJob


class OutboxRepo(Protocol):
    """Jobs waiting to be added to the queue. Never commits."""

    async def add_message(self, job: ResearchJob) -> None:
        """
        Store a job that is delivered at least once after the transaction is committed.

        The commit wakes the relays.
        """
        ...

    async def claim_messages(self, limit: int, duration: timedelta) -> list[OutboxMessage]:
        """
        Reserve up to `limit` of the oldest messages for the caller.

        Messages that another relay has claimed are left out until its claim runs out. So are jobs
        of a kind that this version does not know.
        """
        ...

    async def delete_messages(self, message_ids: Sequence[UUID]) -> None:
        """Remove messages whose jobs are in the queue."""
        ...


class OutboxUnitOfWork(Protocol):
    """
    Transaction over the outbox.

    Changes are saved only by `commit`. Leaving the block rolls back everything else.
    """

    @property
    def outbox_repo(self) -> OutboxRepo: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...


class JobQueue(Protocol):
    """Queue from which workers take their jobs."""

    async def enqueue(self, job: ResearchJob) -> None:
        """Add a job. If this raises, the job may or may not have been added."""
        ...
