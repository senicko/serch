import asyncio

import pytest
from langchain_core.exceptions import IncompleteStreamError, ModelError
from openrouter.errors import OpenRouterError
from pydantic import SecretStr

from serch.infrastructure.llm.openrouter import create_chat_model
from tests.integration.support.openrouter import create_chunk, run_fake_openrouter

DONE = b"data: [DONE]\n\n"


async def stream_answer(base_url: str) -> list[str]:
    """Ask a question and return the parts of the answer that contain text."""

    model = create_chat_model(SecretStr("test-key"), "test/model", base_url)
    return [chunk.text async for chunk in model.astream("Why?") if chunk.text]


async def test_answer_arrives_in_parts() -> None:
    body = [create_chunk("Be"), create_chunk("cause."), create_chunk(finish_reason="stop"), DONE]

    async with run_fake_openrouter(body) as fake:
        assert await stream_answer(fake.base_url) == ["Be", "cause."]


async def test_prompts_go_only_to_providers_that_do_not_store_them() -> None:
    async with run_fake_openrouter([create_chunk("A", "stop"), DONE]) as fake:
        await stream_answer(fake.base_url)

    assert fake.requests[0]["provider"]["data_collection"] == "deny"


async def test_answer_that_is_cut_off_is_not_taken_as_complete() -> None:
    async with run_fake_openrouter([create_chunk("Be")]) as fake:
        with pytest.raises(IncompleteStreamError):
            await stream_answer(fake.base_url)


async def test_provider_failure_during_the_answer_is_not_taken_as_complete() -> None:
    error = {
        "code": 502,
        "message": "Provider disconnected",
    }

    body = [create_chunk("Be"), create_chunk(finish_reason="error", error=error), DONE]

    async with run_fake_openrouter(body) as fake:
        with pytest.raises(IncompleteStreamError):
            await stream_answer(fake.base_url)


async def test_failing_provider_is_reported_at_once() -> None:
    body = b'{"error": {"code": 500, "message": "Internal error"}}'

    async with run_fake_openrouter([body], status=500) as fake, asyncio.timeout(5):
        with pytest.raises(OpenRouterError):
            await stream_answer(fake.base_url)

    assert len(fake.requests) == 1


async def test_refused_request_is_not_worth_a_retry() -> None:
    body = b'{"error": {"code": 401, "message": "User not found"}}'

    async with run_fake_openrouter([body], status=401) as fake:
        with pytest.raises(ModelError) as raised:
            await stream_answer(fake.base_url)

    assert not raised.value.is_retryable
