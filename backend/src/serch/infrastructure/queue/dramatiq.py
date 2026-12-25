import asyncio
import logging
import traceback
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import timedelta
from typing import Protocol
from uuid import UUID

import dramatiq
from dramatiq.asyncio import get_event_loop_thread
from dramatiq.brokers.redis import RedisBroker
from dramatiq.middleware import (
    AsyncIO,
    Middleware,
    MiddlewareError,
    Retries,
    Shutdown,
    ShutdownNotifications,
    TimeLimit,
)

from serch.application.outbox.ports import RunJob

RUN_QUEUE = "runs"
RUN_ACTOR = "research"
"""The name that jobs already in the queue refer to. It covers the runs of every workflow."""

RUN_JOB_TIME_LIMIT = timedelta(hours=1)

logger = logging.getLogger(__name__)


def create_broker(redis_url: str) -> RedisBroker:
    """Create the connection to the queue in Redis. It is opened when it is first used."""

    return RedisBroker(
        url=redis_url,
        middleware=[AsyncIO(), TimeLimit(), ShutdownNotifications(), Retries()],
    )


class DramatiqJobQueue:
    def __init__(self, broker: RedisBroker) -> None:
        self._broker = broker

    async def enqueue(self, job: RunJob) -> None:
        message = dramatiq.Message(
            queue_name=RUN_QUEUE,
            actor_name=RUN_ACTOR,
            args=(str(job.run_id),),
            kwargs={},
            options={},
        )

        await asyncio.to_thread(self._broker.enqueue, message)


class RunJobExecutor(Protocol):
    """Does the work of a run job."""

    async def execute_run(self, run_id: UUID) -> None:
        """
        Work on a run until it ends.

        When the worker shuts down, the call is cancelled and has one second to hand the run over.
        """
        ...


class WorkerBootError(MiddlewareError):
    """The worker could not open what its jobs need, so its process must end."""


class RunExecutorLifespan(Middleware):
    """
    Keeps a run executor open while a worker runs.

    It is opened, used and closed on the event loop of the worker, because async connections belong
    to one loop. That loop is started by the `AsyncIO` middleware, which must come first.
    """

    executor: RunJobExecutor

    is_stopping: bool = False
    """
    Whether the worker is shutting down.

    It is reliable inside a job only if this middleware comes before `ShutdownNotifications`. A job
    that starts too late to be interrupted then sees that the worker is stopping.
    """

    def __init__(
        self, open_executor: Callable[[], AbstractAsyncContextManager[RunJobExecutor]]
    ) -> None:
        self._open_executor = open_executor

    def before_worker_boot(self, broker: dramatiq.Broker, worker: dramatiq.Worker) -> None:
        loop_thread = get_event_loop_thread()
        if loop_thread is None:
            raise WorkerBootError("The AsyncIO middleware must come first")

        self._loop_thread = loop_thread
        self._context = self._open_executor()

        try:
            self.executor = loop_thread.run_coroutine(self._context.__aenter__())
        except Exception as error:
            loop_thread.stop()
            raise WorkerBootError("The run executor could not be opened") from error

        logger.info("Worker is ready for runs")

    def before_worker_shutdown(self, broker: dramatiq.Broker, worker: dramatiq.Worker) -> None:
        self.is_stopping = True

    def after_worker_shutdown(self, broker: dramatiq.Broker, worker: dramatiq.Worker) -> None:
        self._loop_thread.run_coroutine(self._context.__aexit__(None, None, None))
        logger.info("Worker has closed its connections")


def serve_run_jobs(
    broker: RedisBroker,
    open_executor: Callable[[], AbstractAsyncContextManager[RunJobExecutor]],
) -> None:
    """
    Let workers of the broker take run jobs.

    Each worker process opens one executor for all its jobs. Dramatiq never repeats a job, because
    the `runs` table decides whether a run gets another attempt. A worker that is shutting down
    still receives jobs for a moment and puts them back into the queue.
    """

    job_queue = DramatiqJobQueue(broker)
    lifespan = RunExecutorLifespan(open_executor)
    broker.add_middleware(lifespan, after=AsyncIO)

    @dramatiq.actor(
        broker=broker,
        actor_name=RUN_ACTOR,
        queue_name=RUN_QUEUE,
        max_retries=0,
        time_limit=RUN_JOB_TIME_LIMIT.total_seconds() * 1000,
        notify_shutdown=True,
        throws=Shutdown,
    )
    async def execute_run_job(run_id: str) -> None:
        if lifespan.is_stopping:
            await job_queue.enqueue(RunJob(run_id=UUID(run_id)))
            return

        try:
            await lifespan.executor.execute_run(UUID(run_id))
        except Exception as error:
            stack = "".join(traceback.format_tb(error.__traceback__))
            logger.error("Run %s crashed with %s\n%s", run_id, type(error).__name__, stack)
