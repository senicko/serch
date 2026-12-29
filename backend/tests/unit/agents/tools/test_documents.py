# ruff: noqa: ANN401
import json
from datetime import UTC, datetime
from typing import Any
from unittest.mock import create_autospec
from uuid import UUID

import pytest
from langchain_core.messages import ToolMessage

from serch.agents.single import build_single_graph
from serch.agents.tools.documents import create_document_tools
from serch.application.knowledge.service import KnowledgeService
from serch.domain.ingestion.models import Chunk, Region
from serch.domain.knowledge.models import DocumentExcerpt, DocumentOutline, FoundChunk, Section
from serch.domain.projects.errors import DocumentNotFoundError
from serch.domain.projects.models import Document
from tests.unit.support.scripted_model import ScriptedChatModel, text, tool_call

PROJECT_ID = UUID(int=1)
DOCUMENT_ID = UUID(int=2)
CHUNK = Chunk(
    position=12,
    headings=["3. Methods", "3.1. Data"],
    text="We used 78 models.",
    regions=[Region(4, 0, 0, 1, 1), Region(5, 0, 0, 1, 1), Region(5, 0, 0, 1, 1)],
    is_bibliography=False,
)


@pytest.fixture
def knowledge_service() -> Any:
    return create_autospec(KnowledgeService, instance=True)


async def call_tool(knowledge_service: Any, name: str, **args: Any) -> ToolMessage:
    """Let an agent call a tool, and return the result that the model gets."""

    turns = [[tool_call(name, "call-1", json.dumps(args))], [text("Because.")]]
    model = ScriptedChatModel(script={"Why?": turns})

    tools = create_document_tools(PROJECT_ID, knowledge_service)

    await build_single_graph(model, tools).ainvoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": "Why?",
                }
            ]
        }
    )

    result = model.requests[-1][-1]
    assert isinstance(result, ToolMessage)

    return result


async def test_documents_are_listed_with_the_ids_that_other_tools_need(
    knowledge_service: Any,
) -> None:
    knowledge_service.list_documents.return_value = [
        Document(DOCUMENT_ID, PROJECT_ID, "a.pdf", 9, "searchable", None, datetime.now(UTC))
    ]
    result = await call_tool(knowledge_service, "list_documents")

    assert result.text == f"a.pdf, document_id {DOCUMENT_ID}"
    knowledge_service.list_documents.assert_awaited_once_with(PROJECT_ID)


async def test_outline_tells_where_each_section_starts(knowledge_service: Any) -> None:
    outline = DocumentOutline("a.pdf", [Section(["3. Methods", "3.1. Data"], 12, 4)])
    knowledge_service.get_document_outline.return_value = outline
    result = await call_tool(
        knowledge_service, "get_document_outline", document_id=str(DOCUMENT_ID)
    )

    assert "Position 12, page 4: 3. Methods > 3.1. Data" in result.text
    knowledge_service.get_document_outline.assert_awaited_once_with(PROJECT_ID, DOCUMENT_ID)


async def test_found_text_names_its_document_position_and_pages(knowledge_service: Any) -> None:
    knowledge_service.search_chunks.return_value = [FoundChunk(DOCUMENT_ID, "a.pdf", CHUNK)]
    result = await call_tool(
        knowledge_service, "search_documents", query="How many?", document_id=str(DOCUMENT_ID)
    )

    assert result.text == (
        f"a.pdf, document_id {DOCUMENT_ID}\n"
        '<chunk id="00000002-12" position="12" page="4, 5">\n'
        "3. Methods > 3.1. Data\n"
        "We used 78 models.\n"
        "</chunk>"
    )
    assert result.artifact == [f"{DOCUMENT_ID}-12"]
    project_id, query, _, document_id = knowledge_service.search_chunks.call_args.args
    assert (project_id, query, document_id) == (PROJECT_ID, "How many?", DOCUMENT_ID)


@pytest.mark.parametrize(
    ("next_position", "ending"),
    [(13, "The document continues at position 13."), (None, "This is the end of the document.")],
)
async def test_excerpt_tells_where_to_read_on(
    knowledge_service: Any, next_position: int | None, ending: str
) -> None:
    excerpt = DocumentExcerpt("a.pdf", [CHUNK], next_position)
    knowledge_service.read_document.return_value = excerpt
    result = await call_tool(
        knowledge_service, "read_document", document_id=str(DOCUMENT_ID), position=12
    )

    assert "We used 78 models." in result.text
    assert result.text.endswith(ending)
    assert result.artifact == [f"{DOCUMENT_ID}-12"]
    assert knowledge_service.read_document.call_args.args[:3] == (PROJECT_ID, DOCUMENT_ID, 12)


async def test_reading_past_the_end_is_an_error(knowledge_service: Any) -> None:
    knowledge_service.read_document.return_value = DocumentExcerpt("a.pdf", [], None)
    result = await call_tool(
        knowledge_service, "read_document", document_id=str(DOCUMENT_ID), position=99
    )

    assert (result.status, result.text) == ("error", "a.pdf ends before position 99.")


@pytest.mark.parametrize(
    ("tool", "method", "args"),
    [
        ("get_document_outline", "get_document_outline", {}),
        ("read_document", "read_document", {}),
        ("search_documents", "search_chunks", {"query": "models"}),
    ],
)
async def test_unknown_document_is_an_error_that_the_model_can_correct(
    knowledge_service: Any, tool: str, method: str, args: dict[str, str]
) -> None:
    getattr(knowledge_service, method).side_effect = DocumentNotFoundError
    result = await call_tool(knowledge_service, tool, document_id=str(DOCUMENT_ID), **args)

    assert result.status == "error"
    assert "Use an ID from list_documents" in result.text


async def test_file_name_instead_of_an_id_is_an_error_that_the_model_can_correct(
    knowledge_service: Any,
) -> None:
    result = await call_tool(knowledge_service, "read_document", document_id="a.pdf")

    assert result.status == "error"
    assert "document_id" in result.text
    assert "UUID" in result.text
