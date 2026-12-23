from collections.abc import Generator
from contextlib import contextmanager
from http import HTTPStatus
from typing import Annotated, Any
from uuid import UUID

from flask import Blueprint
from flask.typing import ResponseReturnValue
from pydantic import AfterValidator, BaseModel, StringConstraints, field_validator
from pydantic_core import PydanticCustomError

from serch.application.auth.ports import AuthService
from serch.application.projects.ports import ProjectService
from serch.domain.projects.errors import (
    ChatNotFoundError,
    ProjectHasDocumentsError,
    ProjectNotFoundError,
)
from serch.domain.projects.models import Chat, Document, Message, Project
from serch.transport.http.auth import require_current_user
from serch.transport.http.problems import Problem
from serch.transport.http.requests import parse_body
from serch.transport.http.session_cookie import SessionCookie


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
    """`title` is None only if it was left out. An explicit null is invalid."""

    title: Label | None = None

    @field_validator("title", mode="before")
    @classmethod
    def reject_null(cls, title: object) -> object:
        if title is None:
            raise PydanticCustomError("null_title", "Enter a title or leave it out")

        return title


class RenameChatRequest(BaseModel):
    title: Label


@contextmanager
def report_project_errors() -> Generator[None]:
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


def create_projects_blueprint(
    project_service: ProjectService, auth_service: AuthService, cookie: SessionCookie
) -> Blueprint:
    """Create the `/projects` and `/chats` routes. All of them require a login."""

    blueprint = Blueprint("projects", __name__)

    @blueprint.post("/projects")
    def create_project() -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        body = parse_body(CreateProjectRequest)
        project = project_service.create_project(user.id, body.name)

        return {"project": format_project(project)}, 201

    @blueprint.get("/projects")
    def list_projects() -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        projects = project_service.list_projects(user.id)

        return {"projects": [format_project(project) for project in projects]}

    @blueprint.get("/projects/<uuid:project_id>")
    @report_project_errors()
    def show_project(project_id: UUID) -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        project = project_service.get_project(user.id, project_id)

        return {"project": format_project(project)}

    @blueprint.patch("/projects/<uuid:project_id>")
    @report_project_errors()
    def rename_project(project_id: UUID) -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        body = parse_body(RenameProjectRequest)
        project = project_service.rename_project(user.id, project_id, body.name)

        return {"project": format_project(project)}

    @blueprint.delete("/projects/<uuid:project_id>")
    @report_project_errors()
    def delete_project(project_id: UUID) -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        project_service.delete_project(user.id, project_id)
        return "", 204

    @blueprint.get("/projects/<uuid:project_id>/documents")
    @report_project_errors()
    def list_documents(project_id: UUID) -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        documents = project_service.list_documents(user.id, project_id)

        return {"documents": [format_document(document) for document in documents]}

    @blueprint.post("/projects/<uuid:project_id>/chats")
    @report_project_errors()
    def create_chat(project_id: UUID) -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        body = parse_body(CreateChatRequest)
        chat = project_service.create_chat(user.id, project_id, body.title)

        return {"chat": format_chat(chat)}, 201

    @blueprint.get("/projects/<uuid:project_id>/chats")
    @report_project_errors()
    def list_chats(project_id: UUID) -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        chats = project_service.list_chats(user.id, project_id)

        return {"chats": [format_chat(chat) for chat in chats]}

    @blueprint.get("/chats/<uuid:chat_id>")
    @report_project_errors()
    def show_chat(chat_id: UUID) -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        chat = project_service.get_chat(user.id, chat_id)

        return {"chat": format_chat(chat)}

    @blueprint.patch("/chats/<uuid:chat_id>")
    @report_project_errors()
    def rename_chat(chat_id: UUID) -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        body = parse_body(RenameChatRequest)
        chat = project_service.rename_chat(user.id, chat_id, body.title)

        return {"chat": format_chat(chat)}

    @blueprint.delete("/chats/<uuid:chat_id>")
    @report_project_errors()
    def delete_chat(chat_id: UUID) -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        project_service.delete_chat(user.id, chat_id)
        return "", 204

    @blueprint.get("/chats/<uuid:chat_id>/messages")
    @report_project_errors()
    def list_messages(chat_id: UUID) -> ResponseReturnValue:
        user = require_current_user(auth_service, cookie)
        messages = project_service.list_messages(user.id, chat_id)

        return {"messages": [format_message(message) for message in messages]}

    return blueprint
