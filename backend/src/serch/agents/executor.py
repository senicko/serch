import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import aclosing
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.types import StreamPart

from serch.agents.ag_ui import AgUiMapper, list_read_chunks
from serch.agents.citations import CitationFinder
from serch.agents.history import build_history
from serch.agents.run_event_writer import RunEventWriter
from serch.agents.tools import create_agent_tools
from serch.agents.workflows import WorkflowUnavailableError, build_graph
from serch.application.knowledge.service import KnowledgeService
from serch.application.runs.events import build_error_event, build_finished_event
from serch.application.runs.ports import EventLog
from serch.application.runs.service import RunService
from serch.domain.runs.errors import EventLogUnavailableError, RunLostError
from serch.domain.runs.models import Run, RunErrorCode

logger = logging.getLogger(__name__)

LEASE_RENEWAL_SECONDS = 3
RUN_TIME_LIMIT_SECONDS = 15 * 60


class RunCancelledError(Exception):
    """The user asked to cancel the run."""


class RunTimedOutError(Exception):
    """The run took longer than a run may take."""


class EmptyAnswerError(Exception):
    """The graph ended without an answer."""


@dataclass(frozen=True)
class LangGraphRunExecutor:
    """Answers the question of a run and publishes the progress."""

    run_service: RunService
    event_log: EventLog
    model: BaseChatModel
    checkpointer: BaseCheckpointSaver
    knowledge_service: KnowledgeService

    async def execute_run(self, run_id: UUID) -> None:
        """
        Work on a run until it ends, continuing from its last checkpoint if there is one.

        Does nothing if the run has ended or another worker holds it.

        Raises:
            asyncio.CancelledError: The call was cancelled. The run is queued again for another
                worker.
        """

        run = await self.run_service.claim_run(run_id)
        if run is None:
            logger.info("Run %s has nothing left to do", run_id)
            return

        logger.info("Run %s started, attempt %s", run.id, run.attempt)

        try:
            await self._work_on_run(run)
        except RunLostError:
            logger.warning("Run %s was deleted or taken over by another worker", run.id)
            await self.event_log.expire(run.id)
        except EventLogUnavailableError:
            logger.warning("Run %s stopped, because the event log is unavailable", run.id)
        except asyncio.CancelledError:
            logger.info("Run %s is handed to another worker", run.id)
            await self.run_service.release_run(run)
            raise

    async def _work_on_run(self, run: Run) -> None:
        """
        Answer the question, save the outcome, then publish the last event.

        Raises:
            RunLostError: Another worker has taken over the run.
            EventLogUnavailableError: Progress can no longer be published.
        """

        event_writer = await RunEventWriter.open(self.event_log, run)

        try:
            answer, citations = await self._answer_question(run, event_writer)
        except RunLostError, EventLogUnavailableError:
            raise
        except RunCancelledError:
            await event_writer.close_open_items(is_discarded=False)
            last_event = build_finished_event(run, "cancelled")
            await self.run_service.end_cancelled_run(run, event_writer.dump_events(last_event))
        except Exception as error:
            logger.exception("Run %s failed", run.id)
            await event_writer.close_open_items(is_discarded=False)
            error_code = get_error_code(error)
            last_event = build_error_event(error_code)
            await self.run_service.fail_run(run, error_code, event_writer.dump_events(last_event))
        else:
            last_event = build_finished_event(run, "completed")
            await self.run_service.complete_run(
                run, answer, citations, event_writer.dump_events(last_event)
            )

        await event_writer.write([last_event])
        await self.event_log.expire(run.id)
        logger.info("Run %s ended", run.id)

    async def _answer_question(
        self, run: Run, event_writer: RunEventWriter
    ) -> tuple[str, list[str]]:
        """
        Run the graph and return its answer with the IDs of the cited chunks.

        Raises:
            RunCancelledError: The user asked to cancel the run.
            RunTimedOutError: The run took too long.
            RunLostError: Another worker has taken over the run.
        """

        graph_task = asyncio.create_task(self._stream_graph(run, event_writer))
        lease_task = asyncio.create_task(self._renew_lease_until_cancelled(run))
        tasks = (graph_task, lease_task)

        try:
            done, _ = await asyncio.wait(
                tasks,
                timeout=RUN_TIME_LIMIT_SECONDS,
                return_when=asyncio.FIRST_COMPLETED,
            )

            if lease_task in done:
                lease_task.result()
                raise RunCancelledError

            if graph_task not in done:
                raise RunTimedOutError

            return graph_task.result()
        finally:
            for task in tasks:
                task.cancel()

            await asyncio.gather(*tasks, return_exceptions=True)

    async def _renew_lease_until_cancelled(self, run: Run) -> None:
        """
        Renew the lease regularly until the user asks to cancel the run.

        Raises:
            RunLostError: Another worker has taken over the run.
        """

        while True:
            try:
                is_cancel_requested = await self.run_service.renew_lease(run)
            except RunLostError:
                raise
            except Exception:
                logger.exception("The lease of run %s could not be renewed", run.id)
            else:
                if is_cancel_requested:
                    return

            await asyncio.sleep(LEASE_RENEWAL_SECONDS)

    async def _stream_graph(self, run: Run, event_writer: RunEventWriter) -> tuple[str, list[str]]:
        """
        Run the graph to its end and publish what it does.

        Returns:
            The answer, and the IDs of the chunks that it cites.

        Raises:
            EmptyAnswerError: The graph ended without an answer.
        """

        tools = create_agent_tools(run.project_id, self.knowledge_service)
        graph = build_graph(run, self.model, tools, self.checkpointer)
        config: RunnableConfig = {
            "configurable": {
                "thread_id": str(run.graph_thread_id),
            },
        }
        has_checkpoint = bool((await graph.aget_state(config)).values)
        messages = await self.run_service.list_messages(run)
        graph_input = None if has_checkpoint else {"messages": build_history(messages)}

        citation_finder = CitationFinder()
        citation_finder.add_read_chunks(list_read_chunks(event_writer.events))

        for message in messages:
            citation_finder.add_read_chunks(message.citations)

        mapper = AgUiMapper(citation_finder)

        stream = graph.astream(
            graph_input,
            config,
            stream_mode="messages",
            subgraphs=True,
            version="v2",
            durability="sync",
        )

        async with aclosing(cast("AsyncGenerator[StreamPart]", stream)) as parts:
            async for part in parts:
                if part["type"] == "messages":
                    await event_writer.write(mapper.map_part(part))

        state = await graph.aget_state(config)
        answer = state.values["messages"][-1].text.replace("\0", "")
        if not answer.strip():
            raise EmptyAnswerError

        return answer, citation_finder.find_citations(answer)


def get_error_code(error: Exception) -> RunErrorCode:
    """Return the code that tells the client why the run failed."""

    match error:
        case RunTimedOutError():
            return "run-timed-out"
        case WorkflowUnavailableError():
            return "workflow-unavailable"
        case _:
            return "run-failed"
