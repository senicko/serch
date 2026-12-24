from collections.abc import AsyncGenerator, Callable
from contextlib import aclosing
from dataclasses import dataclass

from serch.application.runs.events import build_last_event, build_started_event, dump_event
from serch.application.runs.ports import EventLog, RunUnitOfWork
from serch.domain.runs.errors import RunNotFoundError
from serch.domain.runs.models import Run, RunEnd, RunEvent

LAST_EVENT_TYPES = {"RUN_FINISHED", "RUN_ERROR"}

OPEN_ITEM_CHANGES = {
    "REASONING_START": 1,
    "REASONING_END": -1,
    "REASONING_MESSAGE_START": 1,
    "REASONING_MESSAGE_END": -1,
    "TEXT_MESSAGE_START": 1,
    "TEXT_MESSAGE_END": -1,
    "TOOL_CALL_START": 1,
    "TOOL_CALL_END": -1,
    "SUBAGENT_STARTED": 1,
    "SUBAGENT_FINISHED": -1,
    "SUBAGENT_ERROR": -1,
}
"""How an event changes the number of items that must be closed before `RUN_FINISHED`."""

UNKNOWN_END = RunEnd("failed", "run-failed", None)
"""How a stream ends if the real end of its run is unknown or would make the stream invalid."""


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

        The events of an ended run come from Postgres, those of any other run from the event log.

        The last event is created here if the log does not get it, for example because the worker
        died or the run was cancelled while queued. A worker adds all other events before it ends
        the run. So once the run has ended, a log without new events is complete.

        The stream ends with `RUN_ERROR` if the run was deleted, or if it ended without closing a
        message, tool call or researcher.
        """

        end = await self._find_run_end(run)
        if end is not None:
            for event in list_saved_events(run, end):
                yield event

            return

        is_started = False
        open_items = 0

        async with aclosing(self.event_log.follow(run.id)) as batches:
            async for events in batches:
                for event in events:
                    yield event

                    if event["type"] in LAST_EVENT_TYPES:
                        return

                    is_started = True
                    open_items += OPEN_ITEM_CHANGES.get(event["type"], 0)

                if events:
                    continue

                if end is not None:
                    is_valid = end.status == "failed" or open_items == 0
                    yield dump_event(build_last_event(run, end if is_valid else UNKNOWN_END))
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

    return [dump_event(build_started_event(run)), dump_event(build_last_event(run, end))]
