from collections.abc import AsyncGenerator
from http import HTTPStatus
from typing import Annotated, Any
from uuid import UUID

from ag_ui.core import RunAgentInput, UserMessage
from fastapi import APIRouter, Depends, Response
from fastapi.exceptions import RequestValidationError
from fastapi.sse import EventSourceResponse
from pydantic import AfterValidator, BaseModel, StringConstraints, TypeAdapter, ValidationError

from serch.dependencies import RunServiceDep, RunStreamServiceDep
from serch.domain.projects.models import Message
from serch.domain.runs.errors import ChatHasActiveRunError, RunIdTakenError, RunNotFoundError
from serch.domain.runs.models import Run, RunEvent, RunWithMessages, Workflow
from serch.domain.runs.workflows import DEFAULT_WORKFLOW, WORKFLOWS
from serch.transport.http.auth import CurrentUserDep
from serch.transport.http.problems import Problem
from serch.transport.http.projects import format_chat, report_project_errors
from serch.transport.http.text import reject_nul

type Question = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000),
    AfterValidator(reject_nul),
]
"""The text of a question, without surrounding whitespace."""

QUESTION = TypeAdapter[str](Question)


class StartChatRequest(BaseModel):
    run_id: UUID
    """An ID that the client chooses. Sending it again returns the chat that it has started."""
    question: Question


async def report_run_errors() -> AsyncGenerator[None]:
    """
    Turn the domain exceptions of runs into problems.

    Raises:
        Problem: The run was not found, its ID is taken or the chat has an active run.
    """

    try:
        yield
    except RunNotFoundError as error:
        raise Problem(
            HTTPStatus.NOT_FOUND,
            "run-not-found",
            "Run not found",
            "Its chat may have been deleted. Choose another chat.",
        ) from error
    except ChatHasActiveRunError as error:
        raise Problem(
            HTTPStatus.CONFLICT,
            "chat-has-active-run",
            "The chat is still answering a question",
            "Wait for the answer or cancel it, then ask again.",
        ) from error
    except RunIdTakenError as error:
        raise Problem(
            HTTPStatus.CONFLICT,
            "run-id-taken",
            "The run ID is already used",
            "Send the question again with a new run ID.",
        ) from error


router = APIRouter(
    tags=["Runs"],
    dependencies=[Depends(report_project_errors), Depends(report_run_errors)],
)


def build_input_error(detail: str, *location: str | int) -> RequestValidationError:
    """Return the error for a value in the request body that AG-UI allows, but we do not."""

    return RequestValidationError(
        [
            {
                "type": "unsupported_input",
                "loc": ("body", *location),
                "msg": detail,
            }
        ]
    )


def parse_run_id(run_input: RunAgentInput) -> UUID:
    """
    Return the ID that the client chose for the run.

    Raises:
        RequestValidationError: It is not a UUID.
    """

    try:
        return UUID(run_input.run_id)
    except ValueError as error:
        raise build_input_error("Use a UUID", "runId") from error


def parse_question(run_input: RunAgentInput) -> str:
    """
    Return the text of the last message, without surrounding whitespace.

    Raises:
        RequestValidationError: The last message is not a text from the user, or is not a valid
            question.
    """

    match run_input.messages:
        case [*_, UserMessage(content=str(content))]:
            pass
        case _:
            raise build_input_error("End with a text message from the user", "messages")

    try:
        return QUESTION.validate_python(content)
    except ValidationError as error:
        location = ("body", "messages", len(run_input.messages) - 1, "content")
        raise RequestValidationError(
            [item | {"loc": location} for item in error.errors()]
        ) from error


def parse_workflow(run_input: RunAgentInput) -> Workflow:
    """
    Return the workflow named in `forwardedProps`, or the default one if none is named.

    Raises:
        RequestValidationError: There is no such workflow.
    """

    match run_input.forwarded_props:
        case {"serch.workflow": str(name)} if name in WORKFLOWS:
            return WORKFLOWS[name]
        case {"serch.workflow": _}:
            detail = f"Choose one of: {', '.join(WORKFLOWS)}"
            raise build_input_error(detail, "forwardedProps", "serch.workflow")
        case _:
            return DEFAULT_WORKFLOW


async def start_run(
    user: CurrentUserDep, run_service: RunServiceDep, chat_id: UUID, run_input: RunAgentInput
) -> Run:
    """
    Start the requested run, or return it if it has already started.

    Raises:
        RequestValidationError: The input is not supported.
    """

    if run_input.thread_id != str(chat_id):
        raise build_input_error("Use the ID of the chat", "threadId")

    return await run_service.start_run(
        user.id,
        chat_id,
        parse_run_id(run_input),
        parse_question(run_input),
        parse_workflow(run_input),
    )


async def get_run(user: CurrentUserDep, run_service: RunServiceDep, run_id: UUID) -> Run:
    """Return the run named in the path."""

    return await run_service.get_run(user.id, run_id)


def format_message(message: Message) -> dict[str, Any]:
    """Return an AG-UI message, with `metadata` only if there are citations."""

    formatted: dict[str, Any] = {
        "id": str(message.id),
        "role": message.role,
        "content": message.content,
    }

    if message.citations:
        formatted["metadata"] = {"serch.citations": message.citations}

    return formatted


def format_run(run: RunWithMessages) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "status": run.status,
        "error_code": run.error_code,
        "created_at": run.created_at.isoformat(),
        "messages": [format_message(message) for message in run.messages],
    }


@router.post("/projects/{project_id:uuid}/chats", status_code=HTTPStatus.CREATED)
async def start_chat(
    user: CurrentUserDep, run_service: RunServiceDep, project_id: UUID, body: StartChatRequest
) -> dict[str, Any]:
    chat = await run_service.start_chat(
        user.id,
        project_id,
        body.run_id,
        body.question,
        DEFAULT_WORKFLOW,
    )

    return {"chat": format_chat(chat)}


@router.get("/chats/{chat_id:uuid}/runs")
async def list_runs(
    user: CurrentUserDep, run_service: RunServiceDep, chat_id: UUID
) -> dict[str, Any]:
    runs = await run_service.list_runs(user.id, chat_id)
    return {"runs": [format_run(run) for run in runs]}


@router.post("/chats/{chat_id:uuid}/runs", response_class=EventSourceResponse)
async def stream_started_run(
    run: Annotated[Run, Depends(start_run)], run_stream_service: RunStreamServiceDep
) -> AsyncGenerator[RunEvent]:
    async for event in run_stream_service.stream_run(run):
        yield event


@router.get("/runs/{run_id:uuid}/events", response_class=EventSourceResponse)
async def stream_existing_run(
    run: Annotated[Run, Depends(get_run)], run_stream_service: RunStreamServiceDep
) -> AsyncGenerator[RunEvent]:
    async for event in run_stream_service.stream_run(run):
        yield event


@router.post("/runs/{run_id:uuid}/cancel", status_code=HTTPStatus.ACCEPTED, response_class=Response)
async def cancel_run(user: CurrentUserDep, run_service: RunServiceDep, run_id: UUID) -> None:
    await run_service.cancel_run(user.id, run_id)
