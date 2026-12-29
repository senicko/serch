from collections.abc import AsyncGenerator, Sequence
from datetime import timedelta
from types import TracebackType
from typing import Literal, Protocol, Self
from uuid import UUID

from serch.application.outbox.ports import OutboxRepo
from serch.application.projects.ports import ChatRepo
from serch.domain.projects.models import Message, MessageRole
from serch.domain.runs.models import Run, RunEnd, RunErrorCode, RunEvent, RunWithMessages, Workflow


class RunRepo(Protocol):
    """Reads and changes runs and the messages they add to a chat."""

    async def lock_chat(self, user_id: UUID, chat_id: UUID) -> bool:
        """
        Keep a chat from being deleted until the transaction ends.

        Returns:
            Whether the user has such a chat.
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

    async def list_runs(self, user_id: UUID, chat_id: UUID) -> list[RunWithMessages] | None:
        """Return the runs of a chat, oldest first, or None if the user has no such chat."""
        ...

    async def find_run_end(self, run_id: UUID) -> RunEnd | None:
        """
        Return how the run ended, or None if it is still queued or running.

        Raises:
            RunNotFoundError: The run does not exist.
        """
        ...

    async def claim_run(self, run_id: UUID, lease: timedelta) -> Run | None:
        """
        Give the run to the caller for the length of `lease` and count the attempt.

        Returns:
            The running run, or None if it is unknown or not queued.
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
        error_code: RunErrorCode | None = None,
    ) -> bool:
        """
        End a running run and store its events.

        Returns:
            False if this attempt no longer holds the run. Nothing is changed then.
        """
        ...

    async def release_run(self, run_id: UUID, attempt: int) -> bool:
        """
        Put the run back to queued, so that another worker can claim it.

        Returns:
            False if this attempt no longer holds the run. Nothing is changed then.
        """
        ...

    async def list_messages(self, chat_id: UUID) -> list[Message]:
        """Return the messages of the chat, oldest first."""
        ...

    async def add_message(
        self, run: Run, role: MessageRole, content: str, citations: Sequence[str] = ()
    ) -> None:
        """Add a message to the chat of the run, with the IDs of the chunks that it cites."""
        ...


class RunUnitOfWork(Protocol):
    """
    Transaction over chats, runs, messages and the outbox that is rolled back unless committed.
    """

    @property
    def chat_repo(self) -> ChatRepo: ...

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


class EventLog(Protocol):
    """
    Live events of runs, in the order they happened.

    Every method raises `EventLogUnavailableError` if the log cannot be reached.
    """

    async def open(self, run: Run) -> list[RunEvent]:
        """
        Take over the log for this attempt, so that earlier attempts can no longer append to it.

        Returns:
            The events that earlier attempts have appended.

        Raises:
            RunLostError: A later attempt has already opened the log.
        """
        ...

    async def append(self, run: Run, events: Sequence[RunEvent]) -> None:
        """
        Add events to the end of the log, if it still exists.

        Raises:
            RunLostError: A later attempt has opened the log. Nothing is added.
        """
        ...

    def follow(self, run_id: UUID) -> AsyncGenerator[list[RunEvent]]:
        """
        Yield all events from the first one, then new ones until the caller stops reading.

        Yields:
            The next events, or an empty list if none was added for a few seconds.
        """
        ...

    async def expire(self, run_id: UUID) -> None:
        """Delete the log after readers had time to finish, unless a worker still appends to it."""
        ...


class StalledRunRepo(Protocol):
    """Ends or queues again the runs of all users that no worker is working on."""

    async def cancel_abandoned_runs(self) -> list[UUID]:
        """
        Cancel the runs that the user asked to cancel and that no worker holds.

        Returns:
            The IDs of the cancelled runs.
        """
        ...

    async def fail_abandoned_runs(self, max_attempts: int) -> list[UUID]:
        """
        Fail the runs whose lease has expired and that `max_attempts` workers have claimed.

        Returns:
            The IDs of the failed runs, which never include runs that the user asked to cancel.
        """
        ...

    async def requeue_stalled_runs(self, patience: timedelta) -> list[UUID]:
        """
        Queue the runs again whose lease has expired or that were queued longer than `patience`.

        Returns:
            The IDs of these runs. Each needs a job in the same transaction.
        """
        ...


class CheckpointRepo(Protocol):
    """Deletes the saved states of graph threads."""

    async def delete_unneeded_checkpoints(self, retention: timedelta, limit: int) -> int:
        """
        Delete the checkpoints of graph threads that will not be continued.

        Args:
            retention: How long checkpoints are kept after the last run of their graph thread,
                unless the chat is deleted.
            limit: The largest number of graph threads to clean up.

        Returns:
            The number of graph threads whose checkpoints were deleted.
        """
        ...


class SweeperUnitOfWork(Protocol):
    """
    Transaction over stalled runs, checkpoints and the outbox that is rolled back unless committed.
    """

    @property
    def stalled_run_repo(self) -> StalledRunRepo: ...

    @property
    def checkpoint_repo(self) -> CheckpointRepo: ...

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
