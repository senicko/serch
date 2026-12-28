import json
from datetime import timedelta
from typing import Any

import pytest
from openrouter.errors import OpenRouterError
from pydantic import SecretStr

from serch.domain.knowledge.errors import EmbedderUnavailableError
from serch.infrastructure.llm import embeddings
from serch.infrastructure.llm.embeddings import open_openrouter_embedder
from tests.integration.support.openrouter import run_fake_openrouter


def embed_numbers(request: dict[str, Any]) -> bytes:
    """Give the text "7" the vector [7.0], and answer in the wrong order."""

    data = [
        {
            "object": "embedding",
            "index": index,
            "embedding": [float(text)],
        }
        for index, text in enumerate(request["input"])
    ]
    response = {
        "object": "list",
        "model": "test/embedding",
        "data": data[::-1],
    }

    return json.dumps(response).encode()


async def embed(base_url: str, texts: list[str]) -> list[list[float]]:
    async with open_openrouter_embedder(SecretStr("test-key"), "test/embedding", base_url) as it:
        return await it.embed(texts)


async def test_every_text_gets_its_own_vector_from_a_provider_that_stores_nothing() -> None:
    async with run_fake_openrouter(embed_numbers) as fake:
        vectors = await embed(fake.base_url, [str(number) for number in range(70)])

    assert vectors == [[float(number)] for number in range(70)]
    assert [len(request["input"]) for request in fake.requests] == [32, 32, 6]
    assert fake.requests[0]["provider"]["data_collection"] == "deny"


@pytest.mark.parametrize("status", [402, 429, 503])
async def test_outage_is_reported_as_temporary(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    monkeypatch.setattr(embeddings, "RETRY_DURATION", timedelta(0))
    body = json.dumps({"error": {"code": status, "message": "No"}}).encode()

    async with run_fake_openrouter([body], status) as fake:
        with pytest.raises(EmbedderUnavailableError):
            await embed(fake.base_url, ["1"])


async def test_missing_connection_is_reported_as_temporary(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(embeddings, "RETRY_DURATION", timedelta(0))

    with pytest.raises(EmbedderUnavailableError):
        await embed("http://127.0.0.1:9", ["1"])


async def test_refused_request_is_not_repeated() -> None:
    body = b'{"error": {"code": 401, "message": "User not found"}}'

    async with run_fake_openrouter([body], status=401) as fake:
        with pytest.raises(OpenRouterError):
            await embed(fake.base_url, ["1"])

    assert len(fake.requests) == 1
