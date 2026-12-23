from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from serch.domain.projects.models import Chat, Document, Message, Project


class ProjectService(Protocol):
    """
    Manages the projects of a user and the chats inside them.

    A project or chat that belongs to another user is treated as if it did not exist.
    """

    async def create_project(self, user_id: UUID, name: str) -> Project: ...

    async def list_projects(self, user_id: UUID) -> list[Project]:
        """Return the projects of the user, newest first."""
        ...

    async def get_project(self, user_id: UUID, project_id: UUID) -> Project:
        """
        Return a project.

        Raises:
            ProjectNotFoundError: The user has no such project.
        """
        ...

    async def rename_project(self, user_id: UUID, project_id: UUID, name: str) -> Project:
        """
        Rename a project and return it.

        Raises:
            ProjectNotFoundError: The user has no such project.
        """
        ...

    async def delete_project(self, user_id: UUID, project_id: UUID) -> None:
        """
        Delete a project with its chats and messages.

        Raises:
            ProjectNotFoundError: The user has no such project.
            ProjectHasDocumentsError: The project contains documents. Nothing is deleted.
        """
        ...

    async def list_documents(self, user_id: UUID, project_id: UUID) -> list[Document]:
        """
        Return the documents of a project, newest first.

        Raises:
            ProjectNotFoundError: The user has no such project.
        """
        ...

    async def create_chat(self, user_id: UUID, project_id: UUID, title: str | None) -> Chat:
        """
        Create a chat in a project. Without a title, it gets the default one.

        Raises:
            ProjectNotFoundError: The user has no such project, or it is being deleted.
        """
        ...

    async def list_chats(self, user_id: UUID, project_id: UUID) -> list[Chat]:
        """
        Return the chats of a project, newest first.

        Raises:
            ProjectNotFoundError: The user has no such project.
        """
        ...

    async def get_chat(self, user_id: UUID, chat_id: UUID) -> Chat:
        """
        Return a chat.

        Raises:
            ChatNotFoundError: The user has no such chat.
        """
        ...

    async def rename_chat(self, user_id: UUID, chat_id: UUID, title: str) -> Chat:
        """
        Rename a chat and return it.

        Raises:
            ChatNotFoundError: The user has no such chat.
        """
        ...

    async def delete_chat(self, user_id: UUID, chat_id: UUID) -> None:
        """
        Delete a chat with its messages.

        Raises:
            ChatNotFoundError: The user has no such chat.
        """
        ...

    async def list_messages(self, user_id: UUID, chat_id: UUID) -> list[Message]:
        """
        Return the messages of a chat, oldest first.

        Raises:
            ChatNotFoundError: The user has no such chat.
        """
        ...


class ProjectRepo(Protocol):
    """Projects and their documents, limited to those of the given user. Never commits."""

    async def add_project(self, user_id: UUID, name: str) -> Project: ...

    async def list_projects(self, user_id: UUID) -> list[Project]:
        """Return the projects of the user, newest first."""
        ...

    async def find_project(self, user_id: UUID, project_id: UUID) -> Project | None: ...

    async def rename_project(self, user_id: UUID, project_id: UUID, name: str) -> Project | None:
        """Return the renamed project, or None if the user has no such project."""
        ...

    async def delete_project(self, user_id: UUID, project_id: UUID) -> bool:
        """
        Delete a project with its chats and messages.

        Returns:
            Whether the user had such a project.

        Raises:
            ProjectHasDocumentsError: The project contains documents. The transaction can only
                be rolled back.
        """
        ...

    async def list_documents(self, user_id: UUID, project_id: UUID) -> list[Document]:
        """Return the documents of a project, newest first. Empty if there is no such project."""
        ...


class ChatRepo(Protocol):
    """Chats and their messages, limited to projects of the given user. Never commits."""

    async def add_chat(self, user_id: UUID, project_id: UUID, title: str | None) -> Chat | None:
        """
        Add a chat, with the default title if `title` is None.

        Waits for a concurrent deletion of the project to end.

        Returns:
            The chat, or None if the user has no such project.
        """
        ...

    async def list_chats(self, user_id: UUID, project_id: UUID) -> list[Chat]:
        """Return the chats of a project, newest first. Empty if there is no such project."""
        ...

    async def find_chat(self, user_id: UUID, chat_id: UUID) -> Chat | None: ...

    async def rename_chat(self, user_id: UUID, chat_id: UUID, title: str) -> Chat | None:
        """Return the renamed chat, or None if the user has no such chat."""
        ...

    async def delete_chat(self, user_id: UUID, chat_id: UUID) -> bool:
        """Delete a chat with its messages. Return whether the user had such a chat."""
        ...

    async def list_messages(self, user_id: UUID, chat_id: UUID) -> list[Message]:
        """Return the messages of a chat, oldest first. Empty if there is no such chat."""
        ...


class ProjectUnitOfWork(Protocol):
    """
    Transaction over projects, documents, chats and messages.

    Changes are saved only by `commit`. Leaving the block rolls back everything else.
    """

    @property
    def project_repo(self) -> ProjectRepo: ...

    @property
    def chat_repo(self) -> ChatRepo: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...
