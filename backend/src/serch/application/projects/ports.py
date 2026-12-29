from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from serch.domain.projects.models import Chat, Document, Project


class ProjectRepo(Protocol):
    """Reads and changes projects and their documents, limited to those of the given user."""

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
        """Return the documents of a project, newest first, or none if there is no such project."""
        ...


class ChatRepo(Protocol):
    """Reads and changes chats, limited to projects of the given user if there is one."""

    async def add_chat(self, user_id: UUID, project_id: UUID, title: str) -> Chat | None:
        """
        Add a chat whose title is pending.

        Returns:
            The chat, or None if the user has no such project.
        """
        ...

    async def list_chats(self, user_id: UUID, project_id: UUID) -> list[Chat]:
        """Return the chats of a project, newest first, or none if there is no such project."""
        ...

    async def find_chat(self, user_id: UUID, chat_id: UUID) -> Chat | None: ...

    async def rename_chat(self, user_id: UUID, chat_id: UUID, title: str) -> Chat | None:
        """Return the renamed chat with its final title, or None if the user has no such chat."""
        ...

    async def find_question_to_title(self, chat_id: UUID) -> str | None:
        """Return the first question of a chat, or None if no title is pending."""
        ...

    async def finish_title(self, chat_id: UUID, title: str | None) -> None:
        """
        Make the title of a chat final, if it is pending.

        Args:
            chat_id: The chat, which may have been deleted.
            title: The new title, or None to keep the current one.
        """
        ...

    async def delete_chat(self, user_id: UUID, chat_id: UUID) -> bool:
        """
        Delete a chat with its messages.

        Returns:
            Whether the user had such a chat.
        """
        ...


class ProjectUnitOfWork(Protocol):
    """
    Transaction over projects, documents, chats and messages that is rolled back unless committed.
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
