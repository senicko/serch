import asyncio
import logging
import signal
from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import timedelta

from psycopg_pool import AsyncConnectionPool

from serch.application.documents.sweeper import DocumentSweeperService
from serch.application.ingestion.sweeper import IngestionSweeperService
from serch.application.outbox.service import OutboxService
from serch.application.runs.sweeper import RunSweeperService
from serch.config import FileStorageSettings, KnowledgeSettings, Settings
from serch.infrastructure.persistence.lancedb.chunks import open_lance_chunk_index
from serch.infrastructure.persistence.postgres.documents import PostgresDocumentUnitOfWork
from serch.infrastructure.persistence.postgres.ingestion import PostgresIngestionUnitOfWork
from serch.infrastructure.persistence.postgres.outbox import (
    PostgresOutboxUnitOfWork,
    listen_for_outbox_messages,
)
from serch.infrastructure.persistence.postgres.sweeper import PostgresSweeperUnitOfWork
from serch.infrastructure.queue.dramatiq import DramatiqJobQueue, create_redis_broker
from serch.infrastructure.storage.s3 import open_s3_file_storage

POLL_INTERVAL = timedelta(seconds=5)
SWEEP_INTERVAL = timedelta(seconds=5)
CHECKPOINT_CLEANUP_INTERVAL = timedelta(hours=1)
DOCUMENT_CLEANUP_INTERVAL = timedelta(minutes=1)

logger = logging.getLogger("serch.cmd.relay")


async def run_repeatedly(
    name: str,
    action: Callable[[], Awaitable[object]],
    interval: timedelta,
    wake_up: asyncio.Event | None = None,
) -> None:
    """
    Run an action, wait for the interval and start over, until cancelled.

    Args:
        name: What the action does, for the log.
        action: What to run. If it fails, the error is logged and it runs again after the interval.
        interval: The longest pause between two runs of the action.
        wake_up: Ends the pause early when it is set.
    """

    wake_up = wake_up or asyncio.Event()
    task = asyncio.current_task()

    while True:
        wake_up.clear()

        try:
            await action()
        except Exception:
            logger.exception("%s failed", name)

            if task is not None and task.cancelling():
                return

        with suppress(TimeoutError):
            await asyncio.wait_for(wake_up.wait(), interval.total_seconds())


async def run_relay(
    settings: Settings,
    storage_settings: FileStorageSettings,
    knowledge_settings: KnowledgeSettings,
) -> None:
    """Deliver outbox messages and sweep runs, checkpoints and documents until cancelled."""

    message_added = asyncio.Event()

    async with (
        AsyncConnectionPool(
            settings.database_url,
            min_size=1,
            max_size=settings.relay_database_pool_size,
            open=False,
            check=AsyncConnectionPool.check_connection,
        ) as pool,
        open_s3_file_storage(
            storage_settings.s3_endpoint_url,
            storage_settings.s3_region,
            storage_settings.s3_bucket,
            storage_settings.s3_access_key_id,
            storage_settings.s3_secret_access_key.get_secret_value(),
        ) as file_storage,
        open_lance_chunk_index(
            knowledge_settings.model_embedding,
            storage_settings.s3_endpoint_url,
            storage_settings.s3_region,
            storage_settings.s3_bucket,
            storage_settings.s3_access_key_id,
            storage_settings.s3_secret_access_key.get_secret_value(),
        ) as chunk_index,
    ):
        job_queue = DramatiqJobQueue(create_redis_broker(settings.redis_url))
        outbox_service = OutboxService(lambda: PostgresOutboxUnitOfWork(pool), job_queue)
        run_sweeper_service = RunSweeperService(lambda: PostgresSweeperUnitOfWork(pool))
        ingestion_sweeper_service = IngestionSweeperService(
            lambda: PostgresIngestionUnitOfWork(pool)
        )
        document_sweeper_service = DocumentSweeperService(
            lambda: PostgresDocumentUnitOfWork(pool), file_storage, chunk_index
        )

        async def deliver_all_messages() -> None:
            while count := await outbox_service.deliver_messages():
                logger.info("Jobs added to the queue: %d", count)

        async def delete_all_unneeded_checkpoints() -> None:
            while count := await run_sweeper_service.delete_unneeded_checkpoints():
                logger.info("Graph threads whose checkpoints were deleted: %d", count)

        async def delete_all_unneeded_content() -> None:
            await document_sweeper_service.delete_abandoned_uploads()

            while count := await document_sweeper_service.delete_unneeded_content():
                logger.info("Documents whose files and chunks were deleted: %d", count)

        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(listen_for_outbox_messages(settings.database_url, message_added))
            tasks.create_task(
                run_repeatedly(
                    "Delivering outbox messages", deliver_all_messages, POLL_INTERVAL, message_added
                )
            )
            tasks.create_task(
                run_repeatedly("Sweeping runs", run_sweeper_service.sweep_runs, SWEEP_INTERVAL)
            )
            tasks.create_task(
                run_repeatedly(
                    "Sweeping documents", ingestion_sweeper_service.sweep_documents, SWEEP_INTERVAL
                )
            )
            tasks.create_task(
                run_repeatedly(
                    "Deleting checkpoints",
                    delete_all_unneeded_checkpoints,
                    CHECKPOINT_CLEANUP_INTERVAL,
                )
            )
            tasks.create_task(
                run_repeatedly(
                    "Deleting documents", delete_all_unneeded_content, DOCUMENT_CLEANUP_INTERVAL
                )
            )

            logger.info("Relay started")


async def main() -> None:
    """Run the relay until the process receives SIGTERM or SIGINT."""

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("psycopg.pool").setLevel(logging.WARNING)

    relay = asyncio.create_task(run_relay(Settings(), FileStorageSettings(), KnowledgeSettings()))

    for signal_number in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(signal_number, relay.cancel)

    try:
        await relay
    except asyncio.CancelledError:
        logger.info("Relay stopped")


if __name__ == "__main__":
    asyncio.run(main())
