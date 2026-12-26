import asyncio
import sys

from langchain_core.messages import AIMessageChunk

from serch.agents.single import build_single_graph
from serch.config import ModelSettings
from serch.infrastructure.llm.openrouter import create_chat_model


async def ask(question: str) -> None:
    """Answer a question in the terminal, printing the text as it arrives."""

    settings = ModelSettings()
    graph = build_single_graph(create_chat_model(settings.openrouter_api_key, settings.model_chat))

    graph_input = {
        "messages": [
            {
                "role": "user",
                "content": question,
            }
        ]
    }

    async for part in graph.astream(graph_input, stream_mode="messages", version="v2"):
        chunk, _ = part["data"]

        if isinstance(chunk, AIMessageChunk):
            print(chunk.text, end="", flush=True)

    print()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('usage: uv run scripts/ask.py "<question>"')

    asyncio.run(ask(sys.argv[1]))
