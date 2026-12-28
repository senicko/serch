from collections.abc import Sequence
from typing import Self

from ag_ui.core import BaseEvent

from serch.agents.ag_ui import merge_deltas
from serch.application.runs.events import build_started_event, dump_event, parse_event
from serch.application.runs.open_items import OpenItems
from serch.application.runs.ports import EventLog
from serch.domain.runs.models import Run, RunEvent


class RunEventWriter:
    """Publishes the events of a claimed run, and remembers them until the run is saved."""

    def __init__(self, event_log: EventLog, run: Run, events: list[BaseEvent]) -> None:
        self._event_log = event_log
        self._run = run
        self._events = events
        self._open_items = OpenItems()

        for event in events:
            self._open_items.update(event)

    @classmethod
    async def open(cls, event_log: EventLog, run: Run) -> Self:
        """
        Begin the stream of a run, or continue the one an earlier worker left behind.

        Raises:
            RunLostError: Another worker has taken over the run.
        """

        logged_events = await event_log.open(run)
        event_writer = cls(event_log, run, [parse_event(event) for event in logged_events])

        if logged_events:
            await event_writer.close_open_items(is_discarded=True)
        else:
            await event_writer.write([build_started_event(run)])

        return event_writer

    @property
    def events(self) -> Sequence[BaseEvent]:
        """All events of the run so far, including those of earlier attempts."""

        return self._events

    async def write(self, events: Sequence[BaseEvent]) -> None:
        """
        Publish events to everyone who follows the run.

        Raises:
            RunLostError: Another worker has taken over the run.
        """

        if not events:
            return

        await self._event_log.append(self._run, [dump_event(event) for event in events])
        self._events.extend(events)

        for event in events:
            self._open_items.update(event)

    async def close_open_items(self, *, is_discarded: bool) -> None:
        """End every message, tool call and researcher that has begun but not ended."""

        await self.write(self._open_items.build_closing_events(is_discarded=is_discarded))

    def dump_events(self, last_event: BaseEvent) -> list[RunEvent]:
        """Return everything written so far and `last_event`, in the form that is stored."""

        return [dump_event(event) for event in merge_deltas([*self._events, last_event])]
