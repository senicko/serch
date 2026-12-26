import asyncio
import logging
import signal
from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import timedelta

from psycopg_pool import AsyncConnectionPool

from serch.application.outbox.service import OutboxService
from serch.application.runs.sweeper import RunSweeperService
from serch.config import Settings
from serch.infrastructure.persistence.postgres.outbox import (
    PostgresOutboxUnitOfWork,
    listen_for_outbox_messages,
)
from serch.infrastructure.persistence.postgres.sweeper import PostgresSweeperUnitOfWork
from serch.infrastructure.queue.dramatiq import DramatiqJobQueue, create_redis_broker

POLL_INTERVAL = timedelta(seconds=5)
SWEEP_INTERVAL = timedelta(seconds=5)
CHECKPOINT_CLEANUP_INTERVAL = timedelta(hours=1)

logger = logging.getLogger("serch.cmd.relay")


async def run_repeatedly(
    name: str,
    action: Callable[[], Awaitable[object]],
    interval: timedelta,
    wake_up: asyncio.Event | None = None,
) -> None:
    """
    Run an action, wait for the interval and start over, until cancelled.

    An action that fails is logged and runs again after the interval. A failure while it is being
    cancelled does not hide the cancellation.

    Args:
        name: What the action does, for the log.
        action: What to run.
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


async def run_relay(settings: Settings) -> None:
    """Deliver outbox messages and sweep runs and checkpoints until cancelled."""

    message_added = asyncio.Event()

    async with AsyncConnectionPool(
        settings.database_url,
        min_size=1,
        max_size=settings.relay_database_pool_size,
        open=False,
        check=AsyncConnectionPool.check_connection,
    ) as pool:
        job_queue = DramatiqJobQueue(create_redis_broker(settings.redis_url))
        outbox_service = OutboxService(lambda: PostgresOutboxUnitOfWork(pool), job_queue)
        run_sweeper_service = RunSweeperService(lambda: PostgresSweeperUnitOfWork(pool))

        async def deliver_all_messages() -> None:
            while count := await outbox_service.deliver_messages():
                logger.info("Jobs added to the queue: %d", count)

        async def delete_all_unneeded_checkpoints() -> None:
            while count := await run_sweeper_service.delete_unneeded_checkpoints():
                logger.info("Graph threads whose checkpoints were deleted: %d", count)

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
                    "Deleting checkpoints",
                    delete_all_unneeded_checkpoints,
                    CHECKPOINT_CLEANUP_INTERVAL,
                )
            )

            logger.info("Relay started")


async def main() -> None:
    """Run the relay until the process receives SIGTERM or SIGINT."""

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("psycopg.pool").setLevel(logging.WARNING)

    relay = asyncio.create_task(run_relay(Settings()))

    for signal_number in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(signal_number, relay.cancel)

    try:
        await relay
    except asyncio.CancelledError:
        logger.info("Relay stopped")


if __name__ == "__main__":
    asyncio.run(main())
