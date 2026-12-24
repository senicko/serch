from ag_ui.core import (
    BaseEvent,
    ReasoningMessageStartEvent,
    ReasoningStartEvent,
    SubagentFinishedEvent,
    SubagentStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallArgsEvent,
    ToolCallStartEvent,
)

from serch.agents.ag_ui import close_open_items, merge_deltas
from serch.application.runs.events import dump_event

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


def test_items_open_after_a_crash_are_closed_from_the_inside_and_discarded() -> None:
    events = close_open_items(OPEN_EVENTS, is_discarded=True)
    discarded = {"serch.discarded": True}

    assert [dump_event(event) for event in events] == [
        {
            "type": "REASONING_MESSAGE_END",
            "messageId": "m2-reasoning",
            "subagentRunId": "r2",
            "metadata": discarded,
        },
        {"type": "REASONING_END", "messageId": "m2-reasoning", "subagentRunId": "r2"},
        {
            "type": "SUBAGENT_ERROR",
            "subagentRunId": "r2",
            "message": "Stopped before it finished.",
            "code": "stopped",
        },
        {"type": "TOOL_CALL_END", "toolCallId": "call-1", "metadata": discarded},
    ]


def test_items_open_after_a_cancel_stay_visible() -> None:
    events = close_open_items(OPEN_EVENTS, is_discarded=False)
    assert [event.metadata for event in events] == [None, None, None, None]


def test_interleaved_deltas_are_merged_for_each_item() -> None:
    end = TextMessageEndEvent(message_id="m1", metadata={"serch.discarded": True})
    events: list[BaseEvent] = [
        TextMessageContentEvent(message_id="m1", delta="Atten", metadata={"a": 1, "b": 1}),
        TextMessageContentEvent(message_id="m2", delta="Recurr"),
        ToolCallArgsEvent(tool_call_id="call-1", delta="{"),
        TextMessageContentEvent(message_id="m1", delta="tion", metadata={"b": 2}),
        ToolCallArgsEvent(tool_call_id="call-1", delta="}"),
        end,
        TextMessageContentEvent(message_id="m2", delta="ence"),
    ]

    assert merge_deltas(events) == [
        TextMessageContentEvent(message_id="m1", delta="Attention", metadata={"a": 1, "b": 2}),
        TextMessageContentEvent(message_id="m2", delta="Recurrence"),
        ToolCallArgsEvent(tool_call_id="call-1", delta="{}"),
        end,
    ]
    assert events[0] == TextMessageContentEvent(
        message_id="m1", delta="Atten", metadata={"a": 1, "b": 1}
    )
