import asyncio
import logging
import traceback
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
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

from serch.application.outbox.ports import ChatTitleJob, IngestionJob, Job, RunJob

RUN_QUEUE = "runs"
RUN_ACTOR = "run"
CHAT_TITLE_QUEUE = "chat-titles"
CHAT_TITLE_ACTOR = "chat-title"
MAX_CHAT_TITLE_RETRIES = 3
INGESTION_QUEUE = "ingestion"
INGESTION_ACTOR = "ingestion"
JOB_TIME_LIMIT = timedelta(hours=1)
"""How long any job may take. Every kind of job has a much shorter limit of its own."""

logger = logging.getLogger(__name__)


def create_redis_broker(redis_url: str) -> RedisBroker:
    """Create the connection to the queue in Redis, which opens when it is first used."""

    return RedisBroker(
        url=redis_url,
        middleware=[
            AsyncIO(),
            TimeLimit(),
            ShutdownNotifications(),
            Retries(),
        ],
    )


class DramatiqJobQueue:
    def __init__(self, broker: RedisBroker) -> None:
        self._broker = broker

    async def enqueue(self, job: Job) -> None:
        match job:
            case RunJob(run_id):
                queue_name, actor_name, job_id = RUN_QUEUE, RUN_ACTOR, run_id
            case ChatTitleJob(chat_id):
                queue_name, actor_name, job_id = CHAT_TITLE_QUEUE, CHAT_TITLE_ACTOR, chat_id
            case IngestionJob(document_id):
                queue_name, actor_name, job_id = INGESTION_QUEUE, INGESTION_ACTOR, document_id

        message = dramatiq.Message(
            queue_name=queue_name,
            actor_name=actor_name,
            args=(str(job_id),),
            kwargs={},
            options={},
        )

        await asyncio.to_thread(self._broker.enqueue, message)


class RunExecutor(Protocol):
    """Does the work of a run job."""

    async def execute_run(self, run_id: UUID) -> None:
        """Work on a run until it ends, or hand it over within a second if the call is cancelled."""
        ...


class ChatTitleWriter(Protocol):
    """Does the work of a chat title job."""

    async def write_title(self, chat_id: UUID) -> None:
        """Write the title of a chat within seconds, because a stopping worker waits for it."""
        ...


@dataclass(frozen=True)
class ChatJobExecutors:
    """What a worker needs for the jobs that a question starts."""

    run_executor: RunExecutor
    chat_title_writer: ChatTitleWriter


class DocumentIngester(Protocol):
    """Does the work of an ingestion job."""

    async def ingest_document(self, document_id: UUID) -> None:
        """Read a document, or hand it over within a second if the call is cancelled."""
        ...


class WorkerBootError(MiddlewareError):
    """The worker could not open what its jobs need, so its process must end."""


class ExecutorLifespan[ExecutorT](Middleware):
    """
    Keeps the object that does the work of a worker open while the worker runs.

    This middleware must come after `AsyncIO` and before `ShutdownNotifications`.
    """

    executor: ExecutorT

    is_stopping: bool = False
    """Whether the worker is shutting down."""

    def __init__(self, open_executor: Callable[[], AbstractAsyncContextManager[ExecutorT]]) -> None:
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
            raise WorkerBootError("The connections of the worker could not be opened") from error

        logger.info("Worker is ready for jobs")

    def before_worker_shutdown(self, broker: dramatiq.Broker, worker: dramatiq.Worker) -> None:
        self.is_stopping = True

    def after_worker_shutdown(self, broker: dramatiq.Broker, worker: dramatiq.Worker) -> None:
        self._loop_thread.run_coroutine(self._context.__aexit__(None, None, None))
        logger.info("Worker has closed its connections")


def serve_chat_jobs(
    broker: RedisBroker,
    open_executors: Callable[[], AbstractAsyncContextManager[ChatJobExecutors]],
) -> None:
    """
    Register the functions that workers call for every run job and chat title job in the queue.

    Call this once per process, before the worker starts.

    Args:
        broker: The queue that the jobs come from.
        open_executors: Opens what a worker uses for all its jobs.
    """

    job_queue = DramatiqJobQueue(broker)
    lifespan = ExecutorLifespan(open_executors)
    broker.add_middleware(lifespan, after=AsyncIO)

    @dramatiq.actor(
        broker=broker,
        actor_name=RUN_ACTOR,
        queue_name=RUN_QUEUE,
        max_retries=0,
        time_limit=JOB_TIME_LIMIT.total_seconds() * 1000,
        notify_shutdown=True,
        throws=Shutdown,
    )
    async def execute_run_job(run_id: str) -> None:
        if lifespan.is_stopping:
            await job_queue.enqueue(RunJob(run_id=UUID(run_id)))
            return

        try:
            await lifespan.executor.run_executor.execute_run(UUID(run_id))
        except Exception as error:
            stack = "".join(traceback.format_tb(error.__traceback__))
            logger.error("Run %s crashed with %s\n%s", run_id, type(error).__name__, stack)

    @dramatiq.actor(
        broker=broker,
        actor_name=CHAT_TITLE_ACTOR,
        queue_name=CHAT_TITLE_QUEUE,
        max_retries=MAX_CHAT_TITLE_RETRIES,
    )
    async def execute_chat_title_job(chat_id: str) -> None:
        await lifespan.executor.chat_title_writer.write_title(UUID(chat_id))


def serve_ingestion_jobs(
    broker: RedisBroker,
    open_ingester: Callable[[], AbstractAsyncContextManager[DocumentIngester]],
) -> None:
    """
    Register the function that workers call for every ingestion job in the queue.

    Call this once per process, before the worker starts.

    Args:
        broker: The queue that the jobs come from.
        open_ingester: Opens the ingester that a worker uses for all its jobs.
    """

    job_queue = DramatiqJobQueue(broker)
    lifespan = ExecutorLifespan(open_ingester)
    broker.add_middleware(lifespan, after=AsyncIO)

    @dramatiq.actor(
        broker=broker,
        actor_name=INGESTION_ACTOR,
        queue_name=INGESTION_QUEUE,
        max_retries=0,
        time_limit=JOB_TIME_LIMIT.total_seconds() * 1000,
        notify_shutdown=True,
        throws=Shutdown,
    )
    async def execute_ingestion_job(document_id: str) -> None:
        if lifespan.is_stopping:
            await job_queue.enqueue(IngestionJob(document_id=UUID(document_id)))
            return

        try:
            await lifespan.executor.ingest_document(UUID(document_id))
        except Exception as error:
            stack = "".join(traceback.format_tb(error.__traceback__))
            logger.error(
                "Ingestion of document %s crashed with %s\n%s",
                document_id,
                type(error).__name__,
                stack,
            )
