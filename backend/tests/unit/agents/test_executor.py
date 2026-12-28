# ruff: noqa: ANN401
import asyncio
from dataclasses import replace
from typing import Any
from unittest.mock import create_autospec
from uuid import UUID

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from serch.agents.executor import LangGraphRunExecutor
from serch.application.knowledge.service import KnowledgeService
from serch.application.runs.ports import EventLog
from serch.application.runs.service import RunService
from serch.domain.projects.models import Message
from serch.domain.runs.errors import EventLogUnavailableError, RunLostError
from serch.domain.runs.models import Run
from tests.unit.support.scripted_model import After, ScriptedChatModel, text

RUN_ID = UUID(int=1)
CHAT_ID = UUID(int=2)
PROJECT_ID = UUID(int=4)
RUN = Run(RUN_ID, CHAT_ID, PROJECT_ID, RUN_ID, "single", 1, "running", 1)


class History:
    """What left the executor, in order: stored outcomes and published events."""

    def __init__(self) -> None:
        self.steps: list[str] = []
        self.published: list[dict[str, Any]] = []


@pytest.fixture
def history() -> History:
    return History()


@pytest.fixture
def run_service(history: History) -> Any:
    service = create_autospec(RunService, instance=True)
    service.claim_run.return_value = RUN
    service.renew_lease.return_value = False
    service.list_messages.return_value = [Message(UUID(int=3), "user", "Why?", [])]

    for name in ("complete_run", "end_cancelled_run", "fail_run", "release_run"):
        getattr(service, name).side_effect = lambda *_, name=name: history.steps.append(name)

    return service


@pytest.fixture
def event_log(history: History) -> Any:
    log = create_autospec(EventLog, instance=True)
    log.open.return_value = []

    def publish(_: Run, events: list[dict[str, Any]]) -> None:
        history.published.extend(events)
        history.steps.extend(event["type"] for event in events)

    log.append.side_effect = publish

    return log


def create_executor(run_service: Any, event_log: Any, *reply: Any) -> LangGraphRunExecutor:
    return create_executor_with_model(
        run_service, event_log, ScriptedChatModel(script={"Why?": [list(reply)]})
    )


def create_executor_with_model(
    run_service: Any, event_log: Any, model: ScriptedChatModel
) -> LangGraphRunExecutor:
    knowledge_service = create_autospec(KnowledgeService, instance=True)
    return LangGraphRunExecutor(run_service, event_log, model, InMemorySaver(), knowledge_service)


NEVER = After("the end of the test")


async def test_answer_is_saved_before_the_run_is_reported_as_finished(
    run_service: Any, event_log: Any, history: History
) -> None:
    await create_executor(run_service, event_log, text("Because.")).execute_run(RUN_ID)

    endings = [step for step in history.steps if step in ("complete_run", "RUN_FINISHED")]
    assert endings == ["complete_run", "RUN_FINISHED"]
    run, answer, _, stored_events = run_service.complete_run.call_args.args
    assert (run, answer) == (RUN, "Because.")
    assert stored_events[0]["type"] == "RUN_STARTED"
    assert stored_events[-1] == history.published[-1]


async def test_answer_after_a_crash_cites_what_earlier_attempts_and_answers_have_read(
    run_service: Any, event_log: Any
) -> None:
    document = "0197b5a0-0000-7000-8000-0000a1b2c3d4"
    result = {
        "type": "TOOL_CALL_RESULT",
        "messageId": "result",
        "toolCallId": "call-1",
        "content": "Text",
        "role": "tool",
        "metadata": {"serch.readChunks": [f"{document}-1"]},
    }
    event_log.open.return_value = [result]
    run_service.list_messages.return_value = [
        Message(UUID(int=3), "user", "Why?", []),
        Message(UUID(int=4), "assistant", "So [a1b2c3d4-2].", [f"{document}-2"]),
        Message(UUID(int=5), "user", "Really?", []),
    ]
    answer = "Yes [a1b2c3d4-1][a1b2c3d4-2][a1b2c3d4-3]."
    await create_executor(run_service, event_log, text(answer)).execute_run(RUN_ID)

    _, saved_answer, citations, _ = run_service.complete_run.call_args.args
    assert saved_answer == answer
    assert citations == [f"{document}-1", f"{document}-2"]


async def test_cancelling_stops_a_model_that_is_still_answering(
    run_service: Any, event_log: Any, history: History, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("serch.agents.executor.LEASE_RENEWAL_SECONDS", 0)
    run_service.renew_lease.side_effect = lambda _: "TEXT_MESSAGE_CONTENT" in history.steps
    await create_executor(run_service, event_log, text("Becau"), NEVER).execute_run(RUN_ID)

    assert history.steps[-3:] == ["TEXT_MESSAGE_END", "end_cancelled_run", "RUN_FINISHED"]
    assert history.published[-1]["outcome"] == {"type": "cancelled"}


async def test_run_that_takes_too_long_fails(
    run_service: Any, event_log: Any, history: History, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("serch.agents.executor.RUN_TIME_LIMIT_SECONDS", 0.01)
    await create_executor(run_service, event_log, NEVER).execute_run(RUN_ID)

    assert history.steps[-2:] == ["fail_run", "RUN_ERROR"]
    assert history.published[-1]["code"] == "run-timed-out"


async def test_message_that_broke_off_is_closed_before_the_run_fails(
    run_service: Any, event_log: Any, history: History
) -> None:
    attempts = [[text("Becau"), ConnectionError()] for _ in range(3)]
    model = ScriptedChatModel(script={"Why?": attempts})
    await create_executor_with_model(run_service, event_log, model).execute_run(RUN_ID)

    assert history.steps[-3:] == ["TEXT_MESSAGE_END", "fail_run", "RUN_ERROR"]
    assert history.published[-1]["code"] == "run-failed"


async def test_run_of_a_workflow_that_no_longer_exists_says_so(
    run_service: Any, event_log: Any, history: History
) -> None:
    run_service.claim_run.return_value = replace(RUN, workflow="planned")
    await create_executor(run_service, event_log).execute_run(RUN_ID)

    assert history.steps == ["RUN_STARTED", "fail_run", "RUN_ERROR"]
    assert history.published[-1]["code"] == "workflow-unavailable"


async def test_short_outage_of_the_event_log_leaves_the_run_to_the_sweeper(
    run_service: Any, event_log: Any, history: History
) -> None:
    event_log.append.side_effect = [None, EventLogUnavailableError, None, None]
    await create_executor(run_service, event_log, text("Because.")).execute_run(RUN_ID)

    assert history.steps == []


async def test_lease_is_renewed_again_after_a_failed_renewal(
    run_service: Any, event_log: Any, history: History, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("serch.agents.executor.LEASE_RENEWAL_SECONDS", 0)
    run_service.renew_lease.side_effect = [ConnectionError, True]
    await create_executor(run_service, event_log, NEVER).execute_run(RUN_ID)

    assert history.steps[-2:] == ["end_cancelled_run", "RUN_FINISHED"]


async def test_empty_answer_fails_the_run(
    run_service: Any, event_log: Any, history: History
) -> None:
    await create_executor(run_service, event_log, text(" ")).execute_run(RUN_ID)

    assert history.steps[-2:] == ["fail_run", "RUN_ERROR"]


async def test_worker_that_lost_its_run_leaves_it_alone(
    run_service: Any, event_log: Any, history: History
) -> None:
    run_service.renew_lease.side_effect = RunLostError
    await create_executor(run_service, event_log, NEVER).execute_run(RUN_ID)

    assert history.steps == ["RUN_STARTED"]
    event_log.expire.assert_awaited_once_with(RUN_ID)


async def test_stopping_the_worker_hands_the_run_over(
    run_service: Any, event_log: Any, history: History
) -> None:
    is_working = asyncio.Event()
    run_service.renew_lease.side_effect = lambda _: is_working.set()
    job = asyncio.create_task(create_executor(run_service, event_log, NEVER).execute_run(RUN_ID))
    await is_working.wait()
    job.cancel()

    with pytest.raises(asyncio.CancelledError):
        await job

    assert history.steps == ["RUN_STARTED", "release_run"]
