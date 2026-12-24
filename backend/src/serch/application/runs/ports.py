from datetime import timedelta
from types import TracebackType
from typing import Literal, Protocol, Self
from uuid import UUID

from serch.application.outbox.ports import OutboxRepo
from serch.domain.projects.models import MessageRole
from serch.domain.runs.models import Run, RunEvent, Workflow


class RunRepo(Protocol):
    """Runs and the messages they add to a chat. Never commits."""

    async def lock_chat(self, user_id: UUID, chat_id: UUID) -> bool:
        """
        Keep a chat from being deleted until the transaction ends.

        Waits for a concurrent deletion of the chat to end. Return whether the user has such a chat.
        """
        ...

    async def add_run(self, run_id: UUID, chat_id: UUID, workflow: Workflow) -> Run | None:
        """
        Add a queued run that starts a graph thread of its own.

        Returns:
            The run, or None if the ID is already used.

        Raises:
            ChatHasActiveRunError: Another run of the chat is queued or running. The transaction
                can only be rolled back.
        """
        ...

    async def find_run(self, user_id: UUID, run_id: UUID) -> Run | None:
        """Return the run, or None if the user has no such run."""
        ...

    async def claim_run(self, run_id: UUID, lease: timedelta) -> Run | None:
        """
        Give the run to the caller for the length of `lease` and count the attempt.

        Returns:
            The running run, or None if it is unknown, has ended or is leased by another worker.
        """
        ...

    async def renew_lease(self, run_id: UUID, attempt: int, lease: timedelta) -> bool | None:
        """
        Extend the lease from now on.

        Returns:
            Whether the user has asked to cancel the run, or None if this attempt no longer
            holds it.
        """
        ...

    async def cancel_run(self, user_id: UUID, run_id: UUID) -> bool:
        """
        Cancel a queued run, or note on a running one that the user asked to cancel it.

        Returns:
            Whether the user has such a run and it had not ended.
        """
        ...

    async def end_run(
        self,
        run_id: UUID,
        attempt: int,
        status: Literal["completed", "cancelled", "failed"],
        events: list[RunEvent],
        error_code: str | None = None,
    ) -> bool:
        """
        End a running run and store its events.

        Returns:
            False if this attempt no longer holds the run. Nothing is changed then.
        """
        ...

    async def add_message(self, run: Run, role: MessageRole, content: str) -> None:
        """Add a message to the chat of the run."""
        ...


class RunUnitOfWork(Protocol):
    """
    Transaction over runs, their messages and the outbox.

    Changes are saved only by `commit`. Leaving the block rolls back everything else.
    """

    @property
    def run_repo(self) -> RunRepo: ...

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
