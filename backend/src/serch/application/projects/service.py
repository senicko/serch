from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from serch.application.projects.ports import ProjectUnitOfWork
from serch.domain.projects.errors import ChatNotFoundError, ProjectNotFoundError
from serch.domain.projects.models import Chat, Document, Message, Project


@dataclass(frozen=True)
class OwnerOnlyProjectService:
    unit_of_work: Callable[[], ProjectUnitOfWork]

    def create_project(self, user_id: UUID, name: str) -> Project:
        with self.unit_of_work() as uow:
            project = uow.project_repo.add_project(user_id, name)
            uow.commit()

            return project

    def list_projects(self, user_id: UUID) -> list[Project]:
        with self.unit_of_work() as uow:
            return uow.project_repo.list_projects(user_id)

    def get_project(self, user_id: UUID, project_id: UUID) -> Project:
        with self.unit_of_work() as uow:
            return require_project(uow, user_id, project_id)

    def rename_project(self, user_id: UUID, project_id: UUID, name: str) -> Project:
        with self.unit_of_work() as uow:
            project = uow.project_repo.rename_project(user_id, project_id, name)
            if project is None:
                raise ProjectNotFoundError

            uow.commit()

            return project

    def delete_project(self, user_id: UUID, project_id: UUID) -> None:
        with self.unit_of_work() as uow:
            if not uow.project_repo.delete_project(user_id, project_id):
                raise ProjectNotFoundError

            uow.commit()

    def list_documents(self, user_id: UUID, project_id: UUID) -> list[Document]:
        with self.unit_of_work() as uow:
            require_project(uow, user_id, project_id)
            return uow.project_repo.list_documents(user_id, project_id)

    def create_chat(self, user_id: UUID, project_id: UUID, title: str | None) -> Chat:
        with self.unit_of_work() as uow:
            chat = uow.chat_repo.add_chat(user_id, project_id, title)
            if chat is None:
                raise ProjectNotFoundError

            uow.commit()

            return chat

    def list_chats(self, user_id: UUID, project_id: UUID) -> list[Chat]:
        with self.unit_of_work() as uow:
            require_project(uow, user_id, project_id)
            return uow.chat_repo.list_chats(user_id, project_id)

    def get_chat(self, user_id: UUID, chat_id: UUID) -> Chat:
        with self.unit_of_work() as uow:
            return require_chat(uow, user_id, chat_id)

    def rename_chat(self, user_id: UUID, chat_id: UUID, title: str) -> Chat:
        with self.unit_of_work() as uow:
            chat = uow.chat_repo.rename_chat(user_id, chat_id, title)
            if chat is None:
                raise ChatNotFoundError

            uow.commit()

            return chat

    def delete_chat(self, user_id: UUID, chat_id: UUID) -> None:
        with self.unit_of_work() as uow:
            if not uow.chat_repo.delete_chat(user_id, chat_id):
                raise ChatNotFoundError

            uow.commit()

    def list_messages(self, user_id: UUID, chat_id: UUID) -> list[Message]:
        with self.unit_of_work() as uow:
            require_chat(uow, user_id, chat_id)
            return uow.chat_repo.list_messages(user_id, chat_id)


def require_project(uow: ProjectUnitOfWork, user_id: UUID, project_id: UUID) -> Project:
    """
    Return a project of the user.

    Raises:
        ProjectNotFoundError: The user has no such project.
    """

    project = uow.project_repo.find_project(user_id, project_id)
    if project is None:
        raise ProjectNotFoundError

    return project


def require_chat(uow: ProjectUnitOfWork, user_id: UUID, chat_id: UUID) -> Chat:
    """
    Return a chat in a project of the user.

    Raises:
        ChatNotFoundError: The user has no such chat.
    """

    chat = uow.chat_repo.find_chat(user_id, chat_id)
    if chat is None:
        raise ChatNotFoundError

    return chat
