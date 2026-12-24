from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from serch.application.outbox.ports import ResearchJob
from serch.application.runs.ports import RunUnitOfWork
from serch.domain.projects.errors import ChatNotFoundError
from serch.domain.runs.errors import RunIdTakenError, RunLostError, RunNotFoundError
from serch.domain.runs.models import Run, RunEvent, Workflow

RUN_LEASE = timedelta(seconds=30)


@dataclass(frozen=True)
class RunService:
    """
    Starts and cancels runs for users, and hands them to workers one at a time.

    A chat or run that belongs to another user is treated as if it did not exist. The methods for
    workers take the run that `claim_run` returned.
    """

    unit_of_work: Callable[[], RunUnitOfWork]

    async def start_run(
        self, user_id: UUID, chat_id: UUID, run_id: UUID, question: str, workflow: Workflow
    ) -> Run:
        """
        Save a question and queue a run that answers it.

        The caller chooses the run ID. Using it again in the same chat returns the existing run and
        saves nothing.

        Raises:
            ChatNotFoundError: The user has no such chat.
            ChatHasActiveRunError: Another run of the chat has not ended yet.
            RunIdTakenError: The run ID is used outside this chat.
        """

        async with self.unit_of_work() as uow:
            if not await uow.run_repo.lock_chat(user_id, chat_id):
                raise ChatNotFoundError

            run = await uow.run_repo.add_run(run_id, chat_id, workflow)
            if run is None:
                existing_run = await uow.run_repo.find_run(user_id, run_id)
                if existing_run is None or existing_run.chat_id != chat_id:
                    raise RunIdTakenError

                return existing_run

            await uow.run_repo.add_message(run, "user", question)
            await uow.outbox_repo.add_message(ResearchJob(run_id=run.id))
            await uow.commit()

            return run

    async def cancel_run(self, user_id: UUID, run_id: UUID) -> None:
        """
        Cancel a queued run at once, or ask the worker of a running one to stop.

        Does nothing if the run has ended.

        Raises:
            RunNotFoundError: The user has no such run.
        """

        async with self.unit_of_work() as uow:
            if await uow.run_repo.cancel_run(user_id, run_id):
                await uow.commit()
                return

            if await uow.run_repo.find_run(user_id, run_id) is None:
                raise RunNotFoundError

    async def claim_run(self, run_id: UUID) -> Run | None:
        """
        Give a run to the calling worker until its lease expires.

        Returns:
            The run, or None if there is nothing to do because it has ended, was deleted or is
            leased by another worker.
        """

        async with self.unit_of_work() as uow:
            run = await uow.run_repo.claim_run(run_id, RUN_LEASE)
            await uow.commit()

            return run

    async def renew_lease(self, run: Run) -> bool:
        """
        Extend the lease of a claimed run.

        Returns:
            Whether the user has asked to cancel the run.

        Raises:
            RunLostError: The worker no longer holds the run.
        """

        async with self.unit_of_work() as uow:
            is_cancel_requested = await uow.run_repo.renew_lease(run.id, run.attempt, RUN_LEASE)
            if is_cancel_requested is None:
                raise RunLostError

            await uow.commit()

            return is_cancel_requested

    async def complete_run(self, run: Run, answer: str, events: list[RunEvent]) -> None:
        """
        Save the answer and the events of a claimed run, and end it.

        Raises:
            RunLostError: The worker no longer holds the run. Nothing is saved.
        """

        async with self.unit_of_work() as uow:
            if not await uow.run_repo.end_run(run.id, run.attempt, "completed", events):
                raise RunLostError

            await uow.run_repo.add_message(run, "assistant", answer)
            await uow.commit()

    async def end_cancelled_run(self, run: Run, events: list[RunEvent]) -> None:
        """
        End a claimed run that the user asked to cancel. It adds no answer to the chat.

        Raises:
            RunLostError: The worker no longer holds the run. Nothing is saved.
        """

        async with self.unit_of_work() as uow:
            if not await uow.run_repo.end_run(run.id, run.attempt, "cancelled", events):
                raise RunLostError

            await uow.commit()

    async def fail_run(self, run: Run, error_code: str, events: list[RunEvent]) -> None:
        """
        End a claimed run that cannot be completed. It adds no answer to the chat.

        Raises:
            RunLostError: The worker no longer holds the run. Nothing is saved.
        """

        async with self.unit_of_work() as uow:
            if not await uow.run_repo.end_run(run.id, run.attempt, "failed", events, error_code):
                raise RunLostError

            await uow.commit()
