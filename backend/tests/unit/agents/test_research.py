import json
from unittest.mock import create_autospec
from uuid import UUID

from ag_ui.core import (
    SubagentFinishedEvent,
    SubagentStartedEvent,
    ToolCallResultEvent,
)
from langgraph.checkpoint.memory import InMemorySaver

from serch.agents.research import build_research_graph
from serch.agents.tools.dates import get_current_time
from serch.agents.tools.documents import create_document_tools
from serch.application.knowledge.service import KnowledgeService
from tests.unit.support.graph_streams import CONFIG, stream_events
from tests.unit.support.scripted_model import After, ScriptedChatModel, Turn, text, tool_call

QUESTION = "How do transformers and RNNs differ?"
FIRST_PART = "What is a transformer?"
SECOND_PART = "What is an RNN?"


def ask_researchers(*questions: str) -> Turn:
    return [
        tool_call("research", f"call-{index}", json.dumps({"question": question}), index)
        for index, question in enumerate(questions, start=1)
    ]


async def test_researchers_continue_after_a_crash_where_they_were() -> None:
    checkpointer = InMemorySaver()
    first_model = ScriptedChatModel(
        script={
            QUESTION: [ask_researchers(FIRST_PART, SECOND_PART)],
            FIRST_PART: [[text("Attention.")]],
            SECOND_PART: [
                [
                    After("Attention."),
                    tool_call("get_current_time", "call-3", '{"timezone": "UTC"}'),
                ],
                [text("Recurr"), After("the end of the test")],
            ],
        }
    )
    second_model = ScriptedChatModel(
        script={SECOND_PART: [[text("Recurrence.")]], QUESTION: [[text("Both read text.")]]}
    )

    first_graph = build_research_graph(first_model, [get_current_time], checkpointer)
    await stream_events(first_graph, first_model, QUESTION, stop_after="Recurr")

    second_graph = build_research_graph(second_model, [get_current_time], checkpointer)
    events = await stream_events(second_graph, second_model, None)

    researcher_request, coordinator_request = second_model.requests
    assert [message.type for message in researcher_request] == ["system", "human", "ai", "tool"]
    assert researcher_request[1].text == SECOND_PART
    assert coordinator_request[1].text == QUESTION

    started = next(event for event in events if isinstance(event, SubagentStartedEvent))
    assert (started.parent_tool_call_id, started.description) == ("call-2", SECOND_PART)

    state = await second_graph.aget_state(CONFIG)
    findings = [message.text for message in state.values["messages"] if message.type == "tool"]
    assert findings == ["Attention.", "Recurrence."]
    assert state.values["messages"][-1].text == "Both read text."


async def test_failed_researcher_does_not_prevent_an_answer() -> None:
    model = ScriptedChatModel(
        script={
            QUESTION: [ask_researchers(FIRST_PART, SECOND_PART), [text("Only one part.")]],
            FIRST_PART: [[text("Attention.")]],
            SECOND_PART: [[ConnectionError("secret-host refused")]] * 3,
        }
    )
    graph = build_research_graph(model, [get_current_time], InMemorySaver())
    events = await stream_events(graph, model, QUESTION)

    results = {e.tool_call_id: e for e in events if isinstance(e, ToolCallResultEvent)}
    assert results["call-1"].content == "Attention."
    assert results["call-2"].metadata == {"serch.isError": True}
    assert "secret-host" not in results["call-2"].content

    state = await graph.aget_state(CONFIG)
    assert state.values["messages"][-1].text == "Only one part."


async def test_researchers_read_the_documents_of_the_same_project() -> None:
    knowledge_service = create_autospec(KnowledgeService, instance=True)
    knowledge_service.list_documents.return_value = []
    model = ScriptedChatModel(
        script={
            QUESTION: [ask_researchers(FIRST_PART), [text("Nothing to read.")]],
            FIRST_PART: [[tool_call("list_documents", "call-2", "{}")], [text("No documents.")]],
        }
    )
    tools = create_document_tools(UUID(int=7), knowledge_service)
    graph = build_research_graph(model, tools, InMemorySaver())
    await stream_events(graph, model, QUESTION)

    knowledge_service.list_documents.assert_awaited_once_with(UUID(int=7))


async def test_a_question_gets_at_most_five_researchers() -> None:
    parts = [f"Part {number}?" for number in range(1, 7)]
    model = ScriptedChatModel(
        script={
            QUESTION: [ask_researchers(*parts), [text("Five parts.")]],
            **{part: [[text("Finding.")]] for part in parts},
        }
    )
    graph = build_research_graph(model, [get_current_time], InMemorySaver())
    events = await stream_events(graph, model, QUESTION)

    assert sum(isinstance(event, SubagentFinishedEvent) for event in events) == 5

    state = await graph.aget_state(CONFIG)
    assert state.values["messages"][-1].text == "Five parts."


async def test_coordinator_gets_at_most_thirty_tool_calls() -> None:
    calls: Turn = [
        tool_call("get_current_time", f"call-{index}", '{"timezone": "UTC"}', index)
        for index in range(31)
    ]
    model = ScriptedChatModel(script={QUESTION: [calls, [text("It is noon.")]]})
    graph = build_research_graph(model, [get_current_time], InMemorySaver())
    events = await stream_events(graph, model, QUESTION)

    results = [event for event in events if isinstance(event, ToolCallResultEvent)]
    assert sum(event.metadata is None for event in results) == 30

    state = await graph.aget_state(CONFIG)
    assert state.values["messages"][-1].text == "It is noon."
