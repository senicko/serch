from collections.abc import AsyncGenerator, Sequence
from datetime import timedelta
from types import TracebackType
from typing import Literal, Protocol, Self
from uuid import UUID

from serch.application.outbox.ports import OutboxRepo
from serch.domain.projects.models import Message, MessageRole
from serch.domain.runs.models import Run, RunEnd, RunErrorCode, RunEvent, RunWithMessages, Workflow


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
        End the lease now, so that another worker can claim the run.

        Returns:
            False if this attempt no longer holds the run. Nothing is changed then.
        """
        ...

    async def list_messages(self, chat_id: UUID) -> list[Message]:
        """Return the messages of the chat, oldest first."""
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


class EventLog(Protocol):
    """
    Live events of runs, in the order they happened.

    A log can be read from its first event while a worker still appends to it. It is a copy for
    readers and may be lost. Postgres keeps the events of ended runs.

    Every method raises `EventLogUnavailableError` if the log cannot be reached.
    """

    async def open(self, run: Run) -> list[RunEvent]:
        """
        Take over the log for this attempt of the run.

        Later calls of `append` by an earlier attempt are refused.

        Returns:
            The events that earlier attempts have appended.

        Raises:
            RunLostError: A later attempt has already opened the log.
        """
        ...

    async def append(self, run: Run, events: Sequence[RunEvent]) -> None:
        """
        Add events to the end of the log.

        Does nothing if the log no longer exists, so that a log never starts in the middle.

        Raises:
            RunLostError: A later attempt has opened the log. Nothing is added.
        """
        ...

    def follow(self, run_id: UUID) -> AsyncGenerator[list[RunEvent]]:
        """
        Yield all events from the first one, then new ones as they are appended.

        Yields an empty list when nothing was added for a few seconds, so that the caller can check
        whether the run is still alive. Never ends by itself.
        """
        ...

    async def expire(self, run_id: UUID) -> None:
        """
        Delete the log after readers had time to finish.

        A worker that still appends to the log keeps it from being deleted.
        """
        ...


class StalledRunRepo(Protocol):
    """Runs of all users that no worker is working on. Never commits."""

    async def cancel_abandoned_runs(self) -> list[UUID]:
        """
        Cancel the runs whose lease has expired after the user asked to cancel them.

        Returns:
            The IDs of the cancelled runs.
        """
        ...

    async def fail_abandoned_runs(self, max_attempts: int) -> list[UUID]:
        """
        End the runs whose lease has expired and that `max_attempts` workers have claimed.

        They get the error code `too-many-attempts`. Runs that the user asked to cancel are left
        out, and so are runs that a stopping worker has handed over.

        Returns:
            The IDs of the failed runs.
        """
        ...

    async def mark_stalled_runs_enqueued(self, patience: timedelta) -> list[UUID]:
        """
        Note that new jobs are written now for the runs that need one.

        A run needs a new job when its lease has expired since its last job was written, or when it
        has waited for a worker longer than `patience`.

        Returns:
            The IDs of these runs. Each needs a job in the same transaction.
        """
        ...


class CheckpointRepo(Protocol):
    """Saved states of graph threads. Never commits."""

    async def delete_unneeded_checkpoints(self, retention: timedelta, limit: int) -> int:
        """
        Delete the checkpoints of up to `limit` graph threads that will not be continued.

        These are the threads whose last run ended longer than `retention` ago, and those whose
        chat was deleted.

        Returns:
            The number of graph threads whose checkpoints were deleted.
        """
        ...


class SweeperUnitOfWork(Protocol):
    """
    Transaction over stalled runs, checkpoints and the outbox.

    Changes are saved only by `commit`. Leaving the block rolls back everything else.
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
