from collections.abc import Awaitable, Callable
from unittest.mock import Mock, create_autospec
from uuid import uuid4

import pytest

from serch.application.projects.ports import ChatRepo, ProjectRepo, ProjectUnitOfWork
from serch.application.projects.service import OwnerOnlyProjectService
from serch.domain.projects.errors import ChatNotFoundError, ProjectNotFoundError

USER_ID = uuid4()
ID = uuid4()


@pytest.fixture
def uow() -> Mock:
    """Mock `ProjectUnitOfWork` in which no project or chat exists."""

    uow = create_autospec(ProjectUnitOfWork, instance=True)
    uow.project_repo = create_autospec(ProjectRepo, instance=True)
    uow.project_repo.find_project.return_value = None
    uow.project_repo.rename_project.return_value = None
    uow.project_repo.delete_project.return_value = False
    uow.chat_repo = create_autospec(ChatRepo, instance=True)
    uow.chat_repo.add_chat.return_value = None
    uow.chat_repo.find_chat.return_value = None
    uow.chat_repo.rename_chat.return_value = None
    uow.chat_repo.delete_chat.return_value = False
    uow.__aenter__.return_value = uow
    uow.__aexit__.return_value = None

    return uow


@pytest.mark.parametrize(
    "use_project",
    [
        lambda service: service.get_project(USER_ID, ID),
        lambda service: service.rename_project(USER_ID, ID, "A"),
        lambda service: service.delete_project(USER_ID, ID),
        lambda service: service.list_documents(USER_ID, ID),
        lambda service: service.create_chat(USER_ID, ID, None),
        lambda service: service.list_chats(USER_ID, ID),
    ],
)
async def test_missing_project_is_an_error_and_saves_nothing(
    uow: Mock, use_project: Callable[[OwnerOnlyProjectService], Awaitable[object]]
) -> None:
    with pytest.raises(ProjectNotFoundError):
        await use_project(OwnerOnlyProjectService(lambda: uow))

    uow.commit.assert_not_called()


@pytest.mark.parametrize(
    "use_chat",
    [
        lambda service: service.get_chat(USER_ID, ID),
        lambda service: service.rename_chat(USER_ID, ID, "A"),
        lambda service: service.delete_chat(USER_ID, ID),
        lambda service: service.list_messages(USER_ID, ID),
    ],
)
async def test_missing_chat_is_an_error_and_saves_nothing(
    uow: Mock, use_chat: Callable[[OwnerOnlyProjectService], Awaitable[object]]
) -> None:
    with pytest.raises(ChatNotFoundError):
        await use_chat(OwnerOnlyProjectService(lambda: uow))

    uow.commit.assert_not_called()
