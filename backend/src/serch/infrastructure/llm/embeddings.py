from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import cast

from httpx import TransportError
from openrouter import OpenRouter
from openrouter.errors import NoResponseError, OpenRouterError
from openrouter.operations import CreateEmbeddingsResponseBody
from openrouter.utils import BackoffStrategy, RetryConfig
from pydantic import SecretStr

from serch.domain.knowledge.errors import EmbedderUnavailableError

BATCH_SIZE = 32
"""Texts in one request, which are about 16,000 tokens if they are chunks."""

REQUEST_TIMEOUT = timedelta(seconds=30)

RETRY_DURATION = timedelta(seconds=20)
"""How long a request that fails for a moment is repeated."""

TEMPORARY_CLIENT_ERRORS = {402, 408, 429}
"""Missing credit, a timeout and too many requests, which end without a change in our code."""


class OpenRouterEmbedder:
    """Embeds texts with a model at OpenRouter, only at providers that do not store them."""

    def __init__(self, client: OpenRouter, model: str) -> None:
        self._client = client
        self._model = model

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []

        for start in range(0, len(texts), BATCH_SIZE):
            vectors += await self._embed_batch(texts[start : start + BATCH_SIZE])

        return vectors

    async def _embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        """
        Embed the texts of one request.

        Raises:
            EmbedderUnavailableError: OpenRouter could not be reached or failed repeatedly.
            OpenRouterError: OpenRouter refused the request and would do so again.
        """

        try:
            response = await self._client.embeddings.generate_async(
                input=list(texts),
                model=self._model,
                provider={"data_collection": "deny"},
                retries=create_retry_config(),
                timeout_ms=int(REQUEST_TIMEOUT.total_seconds() * 1000),
            )
        except (TransportError, NoResponseError) as error:
            raise EmbedderUnavailableError from error
        except OpenRouterError as error:
            if error.status_code < 500 and error.status_code not in TEMPORARY_CLIENT_ERRORS:
                raise

            raise EmbedderUnavailableError from error

        data = cast(CreateEmbeddingsResponseBody, response).data
        if len(data) != len(texts):
            raise EmbedderUnavailableError

        data = sorted(data, key=lambda item: item.index or 0)

        return [cast(list[float], item.embedding) for item in data]


def create_retry_config() -> RetryConfig:
    """Create the rule for repeating requests, with growing pauses in between."""

    backoff = BackoffStrategy(
        initial_interval=500,
        max_interval=5000,
        exponent=2,
        max_elapsed_time=int(RETRY_DURATION.total_seconds() * 1000),
    )

    return RetryConfig("backoff", backoff, retry_connection_errors=True)


@asynccontextmanager
async def open_openrouter_embedder(
    api_key: SecretStr, model: str, base_url: str | None = None
) -> AsyncGenerator[OpenRouterEmbedder]:
    """
    Keep an embedder open that connects when it is first used.

    Args:
        api_key: Key for OpenRouter.
        model: OpenRouter name of the embedding model.
        base_url: Address of another server with the same API, or None for OpenRouter.
    """

    async with OpenRouter(api_key=api_key.get_secret_value(), server_url=base_url) as client:
        yield OpenRouterEmbedder(client, model)
