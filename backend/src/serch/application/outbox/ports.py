from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class ResearchJob:
    """A job in which a worker claims a run and works on it until it ends."""

    run_id: UUID


class OutboxRepo(Protocol):
    """Jobs waiting to be added to the queue. Never commits."""

    async def add_message(self, job: ResearchJob) -> None:
        """Store a job that is delivered at least once after the transaction is committed."""
        ...
