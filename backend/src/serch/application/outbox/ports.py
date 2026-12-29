from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID


@dataclass(frozen=True)
class RunJob:
    """A job in which a worker claims a run and works on it until it ends."""

    run_id: UUID


@dataclass(frozen=True)
class ChatTitleJob:
    """A job in which a worker writes the title of a new chat."""

    chat_id: UUID


@dataclass(frozen=True)
class IngestionJob:
    """A job in which a worker claims a document and reads it."""

    document_id: UUID


type Job = RunJob | ChatTitleJob | IngestionJob


@dataclass(frozen=True)
class OutboxMessage:
    """A stored job that is not known to be in the queue yet."""

    id: UUID
    job: Job


class OutboxRepo(Protocol):
    """Reads and changes the jobs that wait to be added to the queue."""

    async def add_message(self, job: Job) -> None:
        """Store a job that is delivered at least once after the transaction is committed."""
        ...

    async def claim_messages(self, limit: int, duration: timedelta) -> list[OutboxMessage]:
        """
        Reserve up to `limit` of the oldest messages for the caller.

        Args:
            limit: The largest number of messages to reserve.
            duration: How long other relays cannot claim the messages.

        Returns:
            The messages, without those of another relay and those with an unknown kind of job.
        """
        ...

    async def delete_messages(self, message_ids: Sequence[UUID]) -> None:
        """Remove messages whose jobs are in the queue."""
        ...


class OutboxUnitOfWork(Protocol):
    """Transaction over the outbox that is rolled back unless committed."""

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

    async def enqueue(self, job: Job) -> None:
        """
        Add a job to the queue.

        Raises:
            Exception: The queue did not confirm the job, which may have been added anyway.
        """
        ...
