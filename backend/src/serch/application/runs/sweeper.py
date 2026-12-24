import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from serch.application.outbox.ports import ResearchJob
from serch.application.runs.ports import SweeperUnitOfWork

MAX_ATTEMPTS = 3
JOB_PATIENCE = timedelta(minutes=5)
CHECKPOINT_RETENTION = timedelta(days=7)
CHECKPOINT_BATCH_SIZE = 100

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RunSweeperService:
    """
    Repairs what workers leave behind when they die.

    Several relays may sweep at the same time.
    """

    unit_of_work: Callable[[], SweeperUnitOfWork]

    async def sweep_runs(self) -> None:
        """
        End or queue again every run that is not progressing.

        A run whose worker died is cancelled if the user asked for it. Otherwise it fails after its
        third attempt, and is queued again before that. A run that has waited for a worker for five
        minutes is also queued again, because its job may be lost.
        """

        async with self.unit_of_work() as uow:
            cancelled_ids = await uow.stalled_run_repo.cancel_abandoned_runs()
            failed_ids = await uow.stalled_run_repo.fail_abandoned_runs(MAX_ATTEMPTS)
            stalled_ids = await uow.stalled_run_repo.mark_stalled_runs_enqueued(JOB_PATIENCE)

            for run_id in stalled_ids:
                await uow.outbox_repo.add_message(ResearchJob(run_id=run_id))

            await uow.commit()

        for run_id in cancelled_ids:
            logger.info("Run %s was cancelled after its worker had died", run_id)

        for run_id in failed_ids:
            logger.error(
                "Run %s failed, because %d workers did not finish it", run_id, MAX_ATTEMPTS
            )

        for run_id in stalled_ids:
            logger.warning("Run %s made no progress and was queued again", run_id)

    async def delete_unneeded_checkpoints(self) -> int:
        """
        Delete one batch of checkpoints that no run will continue from.

        Checkpoints are kept for seven days after the last run of their graph thread has ended.
        Those of a deleted chat are not kept.

        Returns:
            The number of graph threads whose checkpoints were deleted. Zero means none is left.
        """

        async with self.unit_of_work() as uow:
            count = await uow.checkpoint_repo.delete_unneeded_checkpoints(
                CHECKPOINT_RETENTION, CHECKPOINT_BATCH_SIZE
            )

            await uow.commit()

        return count
