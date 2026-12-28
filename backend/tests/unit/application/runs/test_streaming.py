from collections.abc import AsyncGenerator
from typing import Any
from unittest.mock import Mock, create_autospec
from uuid import UUID

import pytest

from serch.application.runs.ports import EventLog, RunRepo, RunUnitOfWork
from serch.application.runs.streaming import RunStreamService
from serch.domain.runs.errors import RunNotFoundError
from serch.domain.runs.models import Run, RunEnd, RunEvent

RUN_ID = UUID("0197b5a0-0000-7000-8000-0000000000a1")
CHAT_ID = UUID("0197b5a0-0000-7000-8000-00000000c4a7")
RUN = Run(RUN_ID, CHAT_ID, UUID(int=9), RUN_ID, "single", 1, "queued", 0)

STARTED = {
    "type": "RUN_STARTED",
    "threadId": str(CHAT_ID),
    "runId": str(RUN_ID),
    "protocolVersion": "1.0",
}
FINISHED = {
    "type": "RUN_FINISHED",
    "threadId": str(CHAT_ID),
    "runId": str(RUN_ID),
    "outcome": {"type": "success"},
}
CANCELLED = FINISHED | {"outcome": {"type": "cancelled"}}

TEXT_START = {
    "type": "TEXT_MESSAGE_START",
    "messageId": "m1",
    "role": "assistant",
}

TEXT = {
    "type": "TEXT_MESSAGE_CONTENT",
    "messageId": "m1",
    "delta": "Because.",
}

TEXT_END = {
    "type": "TEXT_MESSAGE_END",
    "messageId": "m1",
}

SAVED = [STARTED, TEXT_START, TEXT, TEXT_END, FINISHED]

IDLE: list[RunEvent] = []


async def stream_events(
    batches: list[list[RunEvent]], ends: list[RunEnd | RunNotFoundError | None]
) -> list[dict[str, Any]]:
    """
    Return the stream of a run.

    Args:
        batches: What the event log yields.
        ends: What Postgres says about the end of the run, each time it is asked.
    """

    uow = create_autospec(RunUnitOfWork, instance=True)
    uow.run_repo = create_autospec(RunRepo, instance=True)
    uow.run_repo.find_run_end.side_effect = ends
    uow.__aenter__.return_value = uow
    uow.__aexit__.return_value = None

    async def follow(_: UUID) -> AsyncGenerator[list[RunEvent]]:
        for batch in batches:
            yield batch

        pytest.fail("The stream did not end")

    event_log: Mock = create_autospec(EventLog, instance=True)
    event_log.follow = follow

    return [event async for event in RunStreamService(lambda: uow, event_log).stream_run(RUN)]


async def test_live_events_end_with_the_last_event_of_the_log() -> None:
    batches = [[STARTED, TEXT_START], IDLE, [TEXT], [TEXT_END, FINISHED]]
    assert await stream_events(batches, [None, None]) == SAVED


async def test_saved_events_are_sent_if_the_run_ends_before_the_log_is_read() -> None:
    end = RunEnd("completed", None, SAVED)
    assert await stream_events([IDLE], [None, end]) == SAVED


@pytest.mark.parametrize(
    ("end", "last_event"),
    [
        (RunEnd("cancelled", None, None), CANCELLED),
        (
            RunEnd("failed", "too-many-attempts", None),
            {
                "type": "RUN_ERROR",
                "message": "The answer broke off several times. Ask the question again.",
                "code": "too-many-attempts",
            },
        ),
    ],
)
async def test_run_that_ended_without_a_worker_has_a_complete_stream(
    end: RunEnd, last_event: RunEvent
) -> None:
    assert await stream_events([], [end]) == [STARTED, last_event]
    assert await stream_events([IDLE], [None, end]) == [STARTED, last_event]


async def test_missing_last_event_is_added_after_everything_the_worker_wrote() -> None:
    batches = [[STARTED, TEXT_START], IDLE, [TEXT, TEXT_END], IDLE]
    assert await stream_events(batches, [None, RunEnd("completed", None, SAVED)]) == SAVED


@pytest.mark.parametrize(
    ("end", "last_event"),
    [
        (
            RunEnd("failed", "too-many-attempts", None),
            {
                "type": "RUN_ERROR",
                "code": "too-many-attempts",
            },
        ),
        (RunEnd("cancelled", None, None), CANCELLED),
        (
            RunNotFoundError(),
            {
                "type": "RUN_ERROR",
                "code": "run-failed",
            },
        ),
    ],
    ids=["failed", "cancelled", "deleted"],
)
async def test_open_message_of_a_dead_worker_is_closed_before_the_last_event(
    end: RunEnd | RunNotFoundError, last_event: RunEvent
) -> None:
    events = await stream_events([[STARTED, TEXT_START], IDLE, IDLE], [None, end])
    assert events[:-1] == [STARTED, TEXT_START, TEXT_END]
    assert events[-1].items() >= last_event.items()
