from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from serch.application.projects.ports import ProjectUnitOfWork
from serch.domain.projects.errors import ChatNotFoundError, ProjectNotFoundError
from serch.domain.projects.models import Chat, Document, Message, Project


@dataclass(frozen=True)
class ProjectService:
    """
    Manages the projects of a user and the chats inside them.

    A project or chat that belongs to another user is treated as if it did not exist.
    """

    unit_of_work: Callable[[], ProjectUnitOfWork]

    async def create_project(self, user_id: UUID, name: str) -> Project:
        async with self.unit_of_work() as uow:
            project = await uow.project_repo.add_project(user_id, name)
            await uow.commit()
            return project

    async def list_projects(self, user_id: UUID) -> list[Project]:
        """Return the projects of the user, newest first."""

        async with self.unit_of_work() as uow:
            return await uow.project_repo.list_projects(user_id)

    async def get_project(self, user_id: UUID, project_id: UUID) -> Project:
        """
        Return a project.

        Raises:
            ProjectNotFoundError: The user has no such project.
        """

        async with self.unit_of_work() as uow:
            return await require_project(uow, user_id, project_id)

    async def rename_project(self, user_id: UUID, project_id: UUID, name: str) -> Project:
        """
        Rename a project and return it.

        Raises:
            ProjectNotFoundError: The user has no such project.
        """

        async with self.unit_of_work() as uow:
            project = await uow.project_repo.rename_project(user_id, project_id, name)
            if project is None:
                raise ProjectNotFoundError

            await uow.commit()

            return project

    async def delete_project(self, user_id: UUID, project_id: UUID) -> None:
        """
        Delete a project with its chats and messages.

        Raises:
            ProjectNotFoundError: The user has no such project.
            ProjectHasDocumentsError: The project contains documents. Nothing is deleted.
        """

        async with self.unit_of_work() as uow:
            if not await uow.project_repo.delete_project(user_id, project_id):
                raise ProjectNotFoundError

            await uow.commit()

    async def list_documents(self, user_id: UUID, project_id: UUID) -> list[Document]:
        """
        Return the documents of a project, newest first.

        Raises:
            ProjectNotFoundError: The user has no such project.
        """

        async with self.unit_of_work() as uow:
            await require_project(uow, user_id, project_id)
            return await uow.project_repo.list_documents(user_id, project_id)

    async def create_chat(self, user_id: UUID, project_id: UUID, title: str | None) -> Chat:
        """
        Create a chat in a project. Without a title, it gets the default one.

        Raises:
            ProjectNotFoundError: The user has no such project, or it is being deleted.
        """

        async with self.unit_of_work() as uow:
            chat = await uow.chat_repo.add_chat(user_id, project_id, title)
            if chat is None:
                raise ProjectNotFoundError

            await uow.commit()

            return chat

    async def list_chats(self, user_id: UUID, project_id: UUID) -> list[Chat]:
        """
        Return the chats of a project, newest first.

        Raises:
            ProjectNotFoundError: The user has no such project.
        """

        async with self.unit_of_work() as uow:
            await require_project(uow, user_id, project_id)
            return await uow.chat_repo.list_chats(user_id, project_id)

    async def get_chat(self, user_id: UUID, chat_id: UUID) -> Chat:
        """
        Return a chat.

        Raises:
            ChatNotFoundError: The user has no such chat.
        """

        async with self.unit_of_work() as uow:
            return await require_chat(uow, user_id, chat_id)

    async def rename_chat(self, user_id: UUID, chat_id: UUID, title: str) -> Chat:
        """
        Rename a chat and return it.

        Raises:
            ChatNotFoundError: The user has no such chat.
        """

        async with self.unit_of_work() as uow:
            chat = await uow.chat_repo.rename_chat(user_id, chat_id, title)
            if chat is None:
                raise ChatNotFoundError

            await uow.commit()

            return chat

    async def delete_chat(self, user_id: UUID, chat_id: UUID) -> None:
        """
        Delete a chat with its messages.

        Raises:
            ChatNotFoundError: The user has no such chat.
        """

        async with self.unit_of_work() as uow:
            if not await uow.chat_repo.delete_chat(user_id, chat_id):
                raise ChatNotFoundError

            await uow.commit()

    async def list_messages(self, user_id: UUID, chat_id: UUID) -> list[Message]:
        """
        Return the messages of a chat, oldest first.

        Raises:
            ChatNotFoundError: The user has no such chat.
        """

        async with self.unit_of_work() as uow:
            await require_chat(uow, user_id, chat_id)
            return await uow.chat_repo.list_messages(user_id, chat_id)


async def require_project(uow: ProjectUnitOfWork, user_id: UUID, project_id: UUID) -> Project:
    """
    Return a project of the user.

    Raises:
        ProjectNotFoundError: The user has no such project.
    """

    project = await uow.project_repo.find_project(user_id, project_id)
    if project is None:
        raise ProjectNotFoundError

    return project


async def require_chat(uow: ProjectUnitOfWork, user_id: UUID, chat_id: UUID) -> Chat:
    """
    Return a chat in a project of the user.

    Raises:
        ChatNotFoundError: The user has no such chat.
    """

    chat = await uow.chat_repo.find_chat(user_id, chat_id)
    if chat is None:
        raise ChatNotFoundError

    return chat
