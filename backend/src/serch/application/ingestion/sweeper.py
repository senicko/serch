import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from serch.application.ingestion.ports import IngestionUnitOfWork
from serch.application.outbox.ports import IngestionJob

MAX_ATTEMPTS = 3
JOB_PATIENCE = timedelta(minutes=5)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestionSweeperService:
    """Repairs what ingestion workers leave behind when they die, safely alongside other relays."""

    unit_of_work: Callable[[], IngestionUnitOfWork]

    async def sweep_documents(self) -> None:
        """End or queue again every ingestion that is not progressing."""

        async with self.unit_of_work() as uow:
            failed_ids = await uow.ingestion_repo.fail_abandoned_documents(MAX_ATTEMPTS)
            stalled_ids = await uow.ingestion_repo.requeue_stalled_documents(JOB_PATIENCE)

            for document_id in stalled_ids:
                await uow.outbox_repo.add_message(IngestionJob(document_id))

            await uow.commit()

        for document_id in failed_ids:
            logger.error(
                "Document %s failed, because %d workers did not finish it",
                document_id,
                MAX_ATTEMPTS,
            )

        for document_id in stalled_ids:
            logger.warning("Document %s made no progress and was queued again", document_id)
