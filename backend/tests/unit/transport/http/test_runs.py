from typing import Any
from unittest.mock import Mock
from uuid import uuid4

import pytest
from httpx2 import AsyncClient

from serch.domain.runs.errors import ChatHasActiveRunError, RunIdTakenError, RunNotFoundError
from serch.domain.runs.models import Workflow
from tests.unit.support.problems import assert_problem
from tests.unit.support.users import USER

CHAT_ID = uuid4()
RUN_ID = uuid4()
RUNS = f"/chats/{CHAT_ID}/runs"
PROJECT_ID = uuid4()
CHATS = f"/projects/{PROJECT_ID}/chats"


def create_input(content: object = "Why?", **fields: object) -> dict[str, Any]:
    """Return an AG-UI request with one message from the user."""

    messages = [
        {
            "id": "m1",
            "role": "user",
            "content": content,
        }
    ]

    return {
        "threadId": str(CHAT_ID),
        "runId": str(RUN_ID),
        "messages": messages,
    } | fields


@pytest.mark.parametrize(
    ("content", "question"), [(" Why?\n", "Why?"), ("x" * 20_000, "x" * 20_000)]
)
async def test_question_is_answered_with_the_default_workflow(
    user_client: AsyncClient, run_service: Mock, content: str, question: str
) -> None:
    response = await user_client.post(RUNS, json=create_input(content))
    assert response.status_code == 200
    run_service.start_run.assert_called_once_with(
        USER.id, CHAT_ID, RUN_ID, question, Workflow("research", 1)
    )


async def test_last_message_and_named_workflow_are_used(
    user_client: AsyncClient, run_service: Mock
) -> None:
    messages = [
        {
            "id": "m1",
            "role": "user",
            "content": "First",
        },
        {
            "id": "m2",
            "role": "assistant",
            "content": "Because.",
        },
        {
            "id": "m3",
            "role": "user",
            "content": "Second",
        },
    ]
    run_input = create_input(messages=messages, forwardedProps={"serch.workflow": "single"})
    assert (await user_client.post(RUNS, json=run_input)).status_code == 200
    run_service.start_run.assert_called_once_with(
        USER.id, CHAT_ID, RUN_ID, "Second", Workflow("single", 1)
    )


@pytest.mark.parametrize(
    ("run_input", "pointer"),
    [
        (create_input(threadId=str(uuid4())), "#/threadId"),
        (create_input(runId="run-1"), "#/runId"),
        (create_input(messages=[]), "#/messages"),
        (
            create_input(
                messages=[
                    {
                        "id": "m1",
                        "role": "assistant",
                        "content": "A",
                    }
                ]
            ),
            "#/messages",
        ),
        (
            create_input(
                [
                    {
                        "type": "text",
                        "text": "Why?",
                    }
                ]
            ),
            "#/messages",
        ),
        (create_input(" \n"), "#/messages/0/content"),
        (create_input("x" * 20_001), "#/messages/0/content"),
        (create_input("a\0b"), "#/messages/0/content"),
        (create_input(forwardedProps={"serch.workflow": "x"}), "#/forwardedProps/serch.workflow"),
    ],
)
async def test_unsupported_input_is_refused(
    user_client: AsyncClient, run_service: Mock, run_input: dict[str, Any], pointer: str
) -> None:
    response = await user_client.post(RUNS, json=run_input)
    assert_problem(response, 422, "/problems/invalid-request")
    assert [error["pointer"] for error in response.json()["errors"]] == [pointer]
    assert run_service.mock_calls == []


async def test_errors_do_not_repeat_the_input(user_client: AsyncClient) -> None:
    messages = [
        {
            "id": "m1",
            "role": "private text",
            "content": "private text",
        }
    ]

    response = await user_client.post(RUNS, json=create_input(messages=messages))
    assert_problem(response, 422, "/problems/invalid-request")
    assert "private text" not in response.text


@pytest.mark.parametrize(
    ("body", "pointer"),
    [
        ({"run_id": str(RUN_ID)}, "#/question"),
        ({"run_id": str(RUN_ID), "question": " \n"}, "#/question"),
        ({"run_id": "run-1", "question": "Why?"}, "#/run_id"),
    ],
)
async def test_chat_starts_only_with_a_question_and_a_run_id(
    user_client: AsyncClient, run_service: Mock, body: dict[str, str], pointer: str
) -> None:
    response = await user_client.post(CHATS, json=body)
    assert_problem(response, 422, "/problems/invalid-request")
    assert [error["pointer"] for error in response.json()["errors"]] == [pointer]
    assert run_service.mock_calls == []


async def test_other_websites_cannot_start_a_run(
    user_client: AsyncClient, run_service: Mock
) -> None:
    headers = {"Origin": "https://evil.example"}
    response = await user_client.post(RUNS, json=create_input(), headers=headers)
    assert_problem(response, 403, "/problems/origin-not-allowed")
    assert run_service.mock_calls == []


@pytest.mark.parametrize(
    ("error", "status", "problem_type"),
    [
        (ChatHasActiveRunError, 409, "/problems/chat-has-active-run"),
        (RunIdTakenError, 409, "/problems/run-id-taken"),
    ],
)
async def test_refused_run_is_reported_before_the_stream(
    user_client: AsyncClient,
    run_service: Mock,
    error: type[Exception],
    status: int,
    problem_type: str,
) -> None:
    run_service.start_run.side_effect = error
    assert_problem(await user_client.post(RUNS, json=create_input()), status, problem_type)


async def test_missing_run_is_reported_before_the_stream(
    user_client: AsyncClient, run_service: Mock
) -> None:
    run_service.get_run.side_effect = RunNotFoundError
    response = await user_client.get(f"/runs/{RUN_ID}/events")
    assert_problem(response, 404, "/problems/run-not-found")
