from collections.abc import Sequence
from datetime import UTC, datetime
from unittest.mock import Mock, create_autospec
from uuid import UUID

import pytest
from ag_ui.core import BaseEvent
from langchain.tools import BaseTool
from langgraph.checkpoint.memory import InMemorySaver

from serch.agents.tools.dates import get_current_time
from serch.agents.tools.documents import create_document_tools
from serch.agents.workflows import build_graph
from serch.application.knowledge.service import KnowledgeService
from serch.application.runs.events import (
    build_error_event,
    build_finished_event,
    build_started_event,
)
from serch.application.runs.open_items import OpenItems
from serch.domain.ingestion.models import Chunk, Region
from serch.domain.knowledge.models import DocumentExcerpt
from serch.domain.runs.models import Run
from tests.unit.support.graph_streams import stream_events
from tests.unit.support.recorded_streams import check_recorded_stream
from tests.unit.support.scripted_model import (
    After,
    ScriptedChatModel,
    more_args,
    reasoning,
    text,
    tool_call,
)

RUN = Run(
    id=UUID("0197b5a0-0000-7000-8000-0000000000a1"),
    chat_id=UUID("0197b5a0-0000-7000-8000-00000000c4a7"),
    project_id=UUID("0197b5a0-0000-7000-8000-0000000000b0"),
    graph_thread_id=UUID("0197b5a0-0000-7000-8000-0000000000a1"),
    workflow="research",
    workflow_version=1,
    status="running",
    attempt=1,
)
QUESTION = "How do transformers and RNNs differ?"


@pytest.fixture(autouse=True)
def fix_current_time(monkeypatch: pytest.MonkeyPatch) -> None:
    now = Mock(return_value=datetime(2026, 12, 24, 12, tzinfo=UTC))
    monkeypatch.setattr("serch.agents.tools.dates.datetime", Mock(now=now))


async def record(
    model: ScriptedChatModel, stop_after: str | None = None, tools: Sequence[BaseTool] = ()
) -> list[BaseEvent]:
    """Return the events of a run up to its last event, which is missing."""

    graph = build_graph(RUN, model, [get_current_time, *tools], InMemorySaver())
    events = [build_started_event(RUN), *await stream_events(graph, model, QUESTION, stop_after)]

    open_items = OpenItems()

    for event in events:
        open_items.update(event)

    return [*events, *open_items.build_closing_events(is_discarded=False)]


async def test_research_with_two_researchers_in_parallel() -> None:
    model = ScriptedChatModel(
        script={
            QUESTION: [
                [
                    reasoning("Two parts, "),
                    reasoning("so two researchers."),
                    tool_call("research", "call-1", '{"question": '),
                    more_args('"What is a transformer?"}'),
                    tool_call("research", "call-2", '{"question": "What is an RNN?"}', index=1),
                ],
                [
                    text("They differ in "),
                    text("how they read text: $O(1)$ against $O(n)$ steps."),
                ],
            ],
            "What is a transformer?": [
                [
                    reasoning("I should "),
                    After("2026-12-24T12:00:00+00:00"),
                    reasoning("define it."),
                    After("An RNN reads "),
                    text("A transformer uses "),
                    After("An RNN reads one token at a time."),
                    text("attention."),
                ]
            ],
            "What is an RNN?": [
                [
                    After("I should "),
                    tool_call("get_current_time", "call-3", '{"timezone": "UTC"}'),
                ],
                [
                    After("define it."),
                    text("An RNN reads "),
                    After("A transformer uses "),
                    text("one token at a time."),
                ],
            ],
        }
    )

    events = [*await record(model), build_finished_event(RUN, "completed")]
    check_recorded_stream("research", events)


async def test_answer_cites_what_a_researcher_has_read() -> None:
    document_id = "0197b5a0-0000-7000-8000-0000a1b2c3d4"
    chunk = Chunk(
        position=4,
        headings=["3.2 Attention"],
        text="Attention weighs the input.",
        regions=[Region(4, 0.1, 0.2, 0.9, 0.3)],
        is_bibliography=False,
    )
    knowledge_service = create_autospec(KnowledgeService, instance=True)
    knowledge_service.read_document.return_value = DocumentExcerpt("a.pdf", [chunk], None)

    model = ScriptedChatModel(
        script={
            QUESTION: [
                [tool_call("research", "call-1", '{"question": "What is attention?"}')],
                [text("It weighs the input [a1b2"), text("c3d4-4], quickly [a1b2c3d4-9].")],
            ],
            "What is attention?": [
                [tool_call("read_document", "call-2", f'{{"document_id": "{document_id}"}}')],
                [text("It weighs [a1b2c3d4-4].")],
            ],
        }
    )

    tools = create_document_tools(RUN.project_id, knowledge_service)
    events = [*await record(model, tools=tools), build_finished_event(RUN, "completed")]
    check_recorded_stream("cited", events)


async def test_model_call_that_broke_off_is_discarded_and_repeated() -> None:
    model = ScriptedChatModel(
        script={
            QUESTION: [
                [reasoning("Easy."), text("Atten"), ConnectionError()],
                [text("Attention weighs "), text("the input.")],
            ]
        }
    )

    events = [*await record(model), build_finished_event(RUN, "completed")]
    check_recorded_stream("retried", events)


async def test_run_cancelled_while_a_researcher_writes() -> None:
    model = ScriptedChatModel(
        script={
            QUESTION: [
                [
                    reasoning("One part."),
                    tool_call("research", "call-1", '{"question": "What is a transformer?"}'),
                ]
            ],
            "What is a transformer?": [[text("A transformer is"), After("the end of the test")]],
        }
    )

    events = await record(model, stop_after="A transformer is")
    check_recorded_stream("cancelled", [*events, build_finished_event(RUN, "cancelled")])


async def test_failed_tool_call_and_a_run_that_takes_too_long() -> None:
    model = ScriptedChatModel(
        script={
            QUESTION: [
                [tool_call("get_current_time", "call-1", '{"timezone": "Mars"}')],
                [text("The "), After("the end of the test")],
            ]
        }
    )

    events = await record(model, stop_after="The ")
    check_recorded_stream("failed", [*events, build_error_event("run-timed-out")])
