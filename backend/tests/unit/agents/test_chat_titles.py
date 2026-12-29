from unittest.mock import AsyncMock, Mock, create_autospec
from uuid import uuid4

import pytest
from langchain_core.language_models import BaseChatModel, FakeListChatModel

from serch.agents.chat_titles import ChatTitleWriter
from serch.application.projects.service import ProjectService

CHAT_ID = uuid4()


@pytest.fixture
def project_service() -> Mock:
    """Mock `ProjectService` with one chat that waits for its title."""

    project_service = create_autospec(ProjectService, instance=True)
    project_service.find_question_to_title.return_value = "How do they differ?"
    return project_service


@pytest.mark.parametrize(
    ("reply", "title"),
    [
        ("Differences between baselines", "Differences between baselines"),
        ("**Differences between baselines.**\n\nThey differ in", "Differences between baselines"),
        ('# "Learning basic C#".', "Learning basic C#"),
        ("They differ in many ways, " * 4, None),
        (" ** ", None),
    ],
    ids=["plain", "Markdown and more text", "quotation marks", "an answer", "empty"],
)
async def test_only_a_clean_title_replaces_the_first_one(
    project_service: Mock, reply: str, title: str | None
) -> None:
    await ChatTitleWriter(project_service, FakeListChatModel(responses=[reply])).write_title(
        CHAT_ID
    )

    project_service.finish_title.assert_awaited_once_with(CHAT_ID, title)


async def test_failing_model_leaves_no_title_pending(project_service: Mock) -> None:
    model = create_autospec(BaseChatModel, instance=True)
    model.bind.return_value.with_retry.return_value.ainvoke = AsyncMock(side_effect=ConnectionError)

    await ChatTitleWriter(project_service, model).write_title(CHAT_ID)

    project_service.finish_title.assert_awaited_once_with(CHAT_ID, None)


async def test_model_is_not_called_for_a_chat_with_a_final_title(project_service: Mock) -> None:
    project_service.find_question_to_title.return_value = None
    model = create_autospec(BaseChatModel, instance=True)

    await ChatTitleWriter(project_service, model).write_title(CHAT_ID)

    assert model.mock_calls == []
    project_service.finish_title.assert_not_called()
