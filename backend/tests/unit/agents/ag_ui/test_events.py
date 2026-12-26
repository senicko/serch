from ag_ui.core import (
    BaseEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    ToolCallArgsEvent,
)

from serch.agents.ag_ui import merge_deltas


def test_interleaved_deltas_are_merged_for_each_item() -> None:
    end = TextMessageEndEvent(message_id="m1", metadata={"serch.discarded": True})
    events: list[BaseEvent] = [
        TextMessageContentEvent(
            message_id="m1",
            delta="Atten",
            metadata={
                "a": 1,
                "b": 1,
            },
        ),
        TextMessageContentEvent(message_id="m2", delta="Recurr"),
        ToolCallArgsEvent(tool_call_id="call-1", delta="{"),
        TextMessageContentEvent(message_id="m1", delta="tion", metadata={"b": 2}),
        ToolCallArgsEvent(tool_call_id="call-1", delta="}"),
        end,
        TextMessageContentEvent(message_id="m2", delta="ence"),
    ]

    assert merge_deltas(events) == [
        TextMessageContentEvent(
            message_id="m1",
            delta="Attention",
            metadata={
                "a": 1,
                "b": 2,
            },
        ),
        TextMessageContentEvent(message_id="m2", delta="Recurrence"),
        ToolCallArgsEvent(tool_call_id="call-1", delta="{}"),
        end,
    ]
    assert events[0] == TextMessageContentEvent(
        message_id="m1",
        delta="Atten",
        metadata={
            "a": 1,
            "b": 1,
        },
    )
