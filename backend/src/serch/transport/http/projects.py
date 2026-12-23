from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from http import HTTPStatus
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import AfterValidator, BaseModel, StringConstraints, field_validator
from pydantic_core import PydanticCustomError

from serch.application.projects.ports import ProjectService
from serch.domain.auth.models import User
from serch.domain.projects.errors import (
    ChatNotFoundError,
    ProjectHasDocumentsError,
    ProjectNotFoundError,
)
from serch.domain.projects.models import Chat, Document, Message, Project
from serch.transport.http.auth import GetCurrentUser
from serch.transport.http.problems import Problem


def reject_nul(text: str) -> str:
    """
    Return the text unchanged.

    Raises:
        PydanticCustomError: The text contains NUL, which Postgres cannot store.
    """

    if "\0" in text:
        raise PydanticCustomError("nul_character", "Remove the NUL character")

    return text


type Label = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(reject_nul),
]
"""A name or title, without surrounding whitespace."""


class CreateProjectRequest(BaseModel):
    name: Label


class RenameProjectRequest(BaseModel):
    name: Label


class CreateChatRequest(BaseModel):
    title: Label | None = None

    @field_validator("title", mode="before")
    @classmethod
    def reject_null(cls, title: object) -> object:
        if title is None:
            raise PydanticCustomError("null_title", "Enter a title or leave it out")

        return title


class RenameChatRequest(BaseModel):
    title: Label


@asynccontextmanager
async def report_project_errors() -> AsyncGenerator[None]:
    """
    Turn the domain exceptions of projects and chats into problems.

    Raises:
        Problem: The project or chat was not found, or the project cannot be deleted.
    """

    try:
        yield
    except ProjectNotFoundError as error:
        raise Problem(
            HTTPStatus.NOT_FOUND,
            "project-not-found",
            "Project not found",
            "It may have been deleted. Choose another project.",
        ) from error
    except ChatNotFoundError as error:
        raise Problem(
            HTTPStatus.NOT_FOUND,
            "chat-not-found",
            "Chat not found",
            "It may have been deleted. Choose another chat.",
        ) from error
    except ProjectHasDocumentsError as error:
        raise Problem(
            HTTPStatus.CONFLICT,
            "project-has-documents",
            "The project contains documents",
            "Delete its documents first.",
        ) from error


def format_project(project: Project) -> dict[str, Any]:
    return {
        "id": str(project.id),
        "name": project.name,
        "created_at": project.created_at.isoformat(),
    }


def format_chat(chat: Chat) -> dict[str, Any]:
    return {
        "id": str(chat.id),
        "project_id": str(chat.project_id),
        "title": chat.title,
        "created_at": chat.created_at.isoformat(),
    }


def format_document(document: Document) -> dict[str, Any]:
    return {
        "id": str(document.id),
        "project_id": str(document.project_id),
        "file_name": document.file_name,
        "size_bytes": document.size_bytes,
        "status": document.status,
        "created_at": document.created_at.isoformat(),
    }


def format_message(message: Message) -> dict[str, Any]:
    """Return an AG-UI message. `metadata` is left out if there are no citations."""

    formatted: dict[str, Any] = {
        "id": str(message.id),
        "role": message.role,
        "content": message.content,
    }

    if message.citations:
        formatted["metadata"] = {"serch.citations": message.citations}

    return formatted


def create_projects_router(
    project_service: ProjectService, get_current_user: GetCurrentUser
) -> APIRouter:
    """Create the `/projects` and `/chats` routes. All of them require a login."""

    router = APIRouter()
    CurrentUser = Annotated[User, Depends(get_current_user)]

    @router.post("/projects", status_code=HTTPStatus.CREATED)
    async def create_project(user: CurrentUser, body: CreateProjectRequest) -> dict[str, Any]:
        project = await project_service.create_project(user.id, body.name)
        return {"project": format_project(project)}

    @router.get("/projects")
    async def list_projects(user: CurrentUser) -> dict[str, Any]:
        projects = await project_service.list_projects(user.id)
        return {"projects": [format_project(project) for project in projects]}

    @router.get("/projects/{project_id:uuid}")
    @report_project_errors()
    async def show_project(user: CurrentUser, project_id: UUID) -> dict[str, Any]:
        project = await project_service.get_project(user.id, project_id)
        return {"project": format_project(project)}

    @router.patch("/projects/{project_id:uuid}")
    @report_project_errors()
    async def rename_project(
        user: CurrentUser, project_id: UUID, body: RenameProjectRequest
    ) -> dict[str, Any]:
        project = await project_service.rename_project(user.id, project_id, body.name)
        return {"project": format_project(project)}

    @router.delete("/projects/{project_id:uuid}", status_code=HTTPStatus.NO_CONTENT)
    @report_project_errors()
    async def delete_project(user: CurrentUser, project_id: UUID) -> None:
        await project_service.delete_project(user.id, project_id)

    @router.get("/projects/{project_id:uuid}/documents")
    @report_project_errors()
    async def list_documents(user: CurrentUser, project_id: UUID) -> dict[str, Any]:
        documents = await project_service.list_documents(user.id, project_id)
        return {"documents": [format_document(document) for document in documents]}

    @router.post("/projects/{project_id:uuid}/chats", status_code=HTTPStatus.CREATED)
    @report_project_errors()
    async def create_chat(
        user: CurrentUser, project_id: UUID, body: CreateChatRequest
    ) -> dict[str, Any]:
        chat = await project_service.create_chat(user.id, project_id, body.title)
        return {"chat": format_chat(chat)}

    @router.get("/projects/{project_id:uuid}/chats")
    @report_project_errors()
    async def list_chats(user: CurrentUser, project_id: UUID) -> dict[str, Any]:
        chats = await project_service.list_chats(user.id, project_id)
        return {"chats": [format_chat(chat) for chat in chats]}

    @router.get("/chats/{chat_id:uuid}")
    @report_project_errors()
    async def show_chat(user: CurrentUser, chat_id: UUID) -> dict[str, Any]:
        chat = await project_service.get_chat(user.id, chat_id)
        return {"chat": format_chat(chat)}

    @router.patch("/chats/{chat_id:uuid}")
    @report_project_errors()
    async def rename_chat(
        user: CurrentUser, chat_id: UUID, body: RenameChatRequest
    ) -> dict[str, Any]:
        chat = await project_service.rename_chat(user.id, chat_id, body.title)
        return {"chat": format_chat(chat)}

    @router.delete("/chats/{chat_id:uuid}", status_code=HTTPStatus.NO_CONTENT)
    @report_project_errors()
    async def delete_chat(user: CurrentUser, chat_id: UUID) -> None:
        await project_service.delete_chat(user.id, chat_id)

    @router.get("/chats/{chat_id:uuid}/messages")
    @report_project_errors()
    async def list_messages(user: CurrentUser, chat_id: UUID) -> dict[str, Any]:
        messages = await project_service.list_messages(user.id, chat_id)
        return {"messages": [format_message(message) for message in messages]}

    return router
