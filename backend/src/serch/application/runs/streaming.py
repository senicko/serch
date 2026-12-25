from collections.abc import AsyncGenerator, Callable
from contextlib import aclosing
from dataclasses import dataclass

from serch.application.runs.events import (
    build_last_event,
    build_started_event,
    dump_event,
    parse_event,
)
from serch.application.runs.open_items import OpenItems
from serch.application.runs.ports import EventLog, RunUnitOfWork
from serch.domain.runs.errors import RunNotFoundError
from serch.domain.runs.models import Run, RunEnd, RunEvent

LAST_EVENT_TYPES = {"RUN_FINISHED", "RUN_ERROR"}

UNKNOWN_END = RunEnd("failed", "run-failed", None)
"""How a stream ends if its run was deleted."""


@dataclass(frozen=True)
class RunStreamService:
    """
    Sends the events of runs to readers, during a run and after it.

    It does not check who owns a run. Pass only runs that `RunService` returned for the reader.
    """

    unit_of_work: Callable[[], RunUnitOfWork]
    event_log: EventLog

    async def stream_run(self, run: Run) -> AsyncGenerator[RunEvent]:
        """
        Yield all events of a run, from `RUN_STARTED` to exactly one last event.

        If the run has already ended, its events come from Postgres. Otherwise they come from the
        event log as they happen.

        The log may never get a last event, for example because the worker died. Once the run has
        ended and the log has nothing new, this method completes the stream itself. It closes the
        messages, tool calls and researchers that are still open, then yields the last event. No
        event is missed, because a worker adds all events but the last before it ends the run.

        If the run was deleted, the last event is `RUN_ERROR`.
        """

        end = await self._find_run_end(run)
        if end is not None:
            for event in list_saved_events(run, end):
                yield event

            return

        is_started = False
        open_items = OpenItems()

        async with aclosing(self.event_log.follow(run.id)) as batches:
            async for events in batches:
                for event in events:
                    yield event

                    if event["type"] in LAST_EVENT_TYPES:
                        return

                    is_started = True
                    open_items.update(parse_event(event))

                if events:
                    continue

                if end is not None:
                    for event in open_items.build_closing_events(is_discarded=False):
                        yield dump_event(event)

                    yield dump_event(build_last_event(run, end))
                    return

                end = await self._find_run_end(run)
                if end is not None and not is_started:
                    for event in list_saved_events(run, end):
                        yield event

                    return

    async def _find_run_end(self, run: Run) -> RunEnd | None:
        """Return how the run ended, or None if it is still queued or running."""

        async with self.unit_of_work() as uow:
            try:
                return await uow.run_repo.find_run_end(run.id)
            except RunNotFoundError:
                return UNKNOWN_END


def list_saved_events(run: Run, end: RunEnd) -> list[RunEvent]:
    """Return the events saved with an ended run, or the shortest valid stream if there are none."""

    if end.events is not None:
        return end.events

    # No worker saved any events, because the run was cancelled while it was queued, its worker died
    # or it was deleted. The reader still has to learn how it ended.
    return [dump_event(build_started_event(run)), dump_event(build_last_event(run, end))]
