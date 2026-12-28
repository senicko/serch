from typing import Any

from ag_ui.core import BaseEvent, ReasoningStartEvent
from langchain_core.messages import AIMessage, AIMessageChunk, AnyMessage, ToolMessage
from langgraph.types import MessagesStreamPart

from serch.agents.ag_ui import AgUiMapper
from serch.agents.citations import CitationFinder


def create_part(message: AnyMessage, research_call_id: str | None = None) -> MessagesStreamPart:
    """Return a part of the coordinator, or of the researcher that works on a `research` call."""

    metadata: dict[str, Any] = {}

    if research_call_id is not None:
        metadata = {
            "research_tool_call_id": research_call_id,
            "research_question": "What?",
        }

    return {
        "type": "messages",
        "ns": (),
        "data": (message, metadata),
    }


def describe(events: list[BaseEvent]) -> list[tuple[str, dict[str, Any] | None]]:
    return [(event.type.value, event.metadata) for event in events]


def test_only_the_same_agent_replaces_a_message_that_broke_off() -> None:
    mapper = AgUiMapper(CitationFinder())
    mapper.map_part(create_part(AIMessageChunk(content="Atten", id="broken"), "call-1"))

    other_events = mapper.map_part(
        create_part(AIMessageChunk(content="Recurr", id="other"), "call-2")
    )
    assert "TEXT_MESSAGE_END" not in [type for type, _ in describe(other_events)]

    events = mapper.map_part(create_part(AIMessageChunk(content="Attention", id="new"), "call-1"))
    assert describe(events) == [
        ("TEXT_MESSAGE_END", {"serch.discarded": True}),
        ("TEXT_MESSAGE_START", None),
        ("TEXT_MESSAGE_CONTENT", None),
    ]


def test_reasoning_that_goes_on_after_text_is_a_new_item() -> None:
    mapper = AgUiMapper(CitationFinder())
    chunks = [
        AIMessageChunk(content="", id="m1", additional_kwargs={"reasoning_content": "First."}),
        AIMessageChunk(content="Attention", id="m1"),
        AIMessageChunk(content="", id="m1", additional_kwargs={"reasoning_content": "Then."}),
    ]
    events = [event for chunk in chunks for event in mapper.map_part(create_part(chunk))]

    reasoning_ids = [e.message_id for e in events if isinstance(e, ReasoningStartEvent)]
    assert reasoning_ids == ["m1-reasoning-1", "m1-reasoning-2"]


def test_model_that_does_not_stream_gives_the_same_events() -> None:
    message = AIMessage(
        "Let me look.",
        id="m1",
        additional_kwargs={"reasoning_content": "The clock."},
        tool_calls=[
            {
                "name": "get_current_time",
                "args": {"timezone": "UTC"},
                "id": "call-1",
            },
            {
                "name": "get_current_time",
                "args": {"timezone": "Asia/Tokyo"},
                "id": "call-2",
            },
        ],
    )

    events = AgUiMapper(CitationFinder()).map_part(create_part(message))
    assert describe(events) == [
        ("REASONING_START", None),
        ("REASONING_MESSAGE_START", None),
        ("REASONING_MESSAGE_CONTENT", None),
        ("REASONING_MESSAGE_END", None),
        ("REASONING_END", None),
        ("TEXT_MESSAGE_START", None),
        ("TEXT_MESSAGE_CONTENT", None),
        ("TOOL_CALL_START", None),
        ("TOOL_CALL_ARGS", None),
        ("TOOL_CALL_START", None),
        ("TOOL_CALL_ARGS", None),
        ("TEXT_MESSAGE_END", None),
        ("TOOL_CALL_END", None),
        ("TOOL_CALL_END", None),
    ]


def test_researcher_that_fails_is_closed_before_its_result() -> None:
    mapper = AgUiMapper(CitationFinder())
    mapper.map_part(create_part(AIMessageChunk(content="Atten", id="m1"), "call-1"))

    result = ToolMessage("This tool failed.", id="m2", tool_call_id="call-1", status="error")
    assert describe(mapper.map_part(create_part(result))) == [
        ("TEXT_MESSAGE_END", None),
        ("SUBAGENT_ERROR", None),
        ("TOOL_CALL_RESULT", {"serch.isError": True}),
    ]


def test_researcher_can_continue_with_the_result_of_an_earlier_attempt() -> None:
    result = ToolMessage("2026-12-24T12:00:00+00:00", id="m1", tool_call_id="call-3")
    events = AgUiMapper(CitationFinder()).map_part(create_part(result, "call-1"))
    assert describe(events) == [("SUBAGENT_STARTED", None), ("TOOL_CALL_RESULT", None)]
