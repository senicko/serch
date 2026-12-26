from ag_ui.core import (
    BaseEvent,
    ReasoningMessageStartEvent,
    ReasoningStartEvent,
    SubagentFinishedEvent,
    SubagentStartedEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallStartEvent,
)

from serch.application.runs.events import dump_event
from serch.application.runs.open_items import OpenItems

OPEN_EVENTS: list[BaseEvent] = [
    TextMessageStartEvent(message_id="m1"),
    ToolCallStartEvent(tool_call_id="call-1", tool_call_name="research"),
    TextMessageEndEvent(message_id="m1"),
    SubagentStartedEvent(subagent_run_id="r1", name="researcher"),
    SubagentStartedEvent(subagent_run_id="r2", name="researcher"),
    ReasoningStartEvent(message_id="m2-reasoning", subagent_run_id="r2"),
    ReasoningMessageStartEvent(message_id="m2-reasoning", subagent_run_id="r2"),
    SubagentFinishedEvent(subagent_run_id="r1"),
]
"""Leaves a tool call and a researcher with reasoning open."""


def build_closing_events(events: list[BaseEvent], *, is_discarded: bool) -> list[BaseEvent]:
    open_items = OpenItems()

    for event in events:
        open_items.update(event)

    return open_items.build_closing_events(is_discarded=is_discarded)


def test_items_open_after_a_crash_are_closed_from_the_inside_and_discarded() -> None:
    events = build_closing_events(OPEN_EVENTS, is_discarded=True)
    discarded = {"serch.discarded": True}

    assert [dump_event(event) for event in events] == [
        {
            "type": "REASONING_MESSAGE_END",
            "messageId": "m2-reasoning",
            "subagentRunId": "r2",
            "metadata": discarded,
        },
        {
            "type": "REASONING_END",
            "messageId": "m2-reasoning",
            "subagentRunId": "r2",
        },
        {
            "type": "SUBAGENT_ERROR",
            "subagentRunId": "r2",
            "message": "Stopped before it finished.",
            "code": "stopped",
        },
        {
            "type": "TOOL_CALL_END",
            "toolCallId": "call-1",
            "metadata": discarded,
        },
    ]


def test_items_open_after_a_cancel_stay_visible() -> None:
    events = build_closing_events(OPEN_EVENTS, is_discarded=False)
    assert [event.metadata for event in events] == [None, None, None, None]
