import asyncio
import sys
from uuid import UUID

from langchain_core.messages import AIMessageChunk
from psycopg_pool import AsyncConnectionPool

from serch.agents.single import build_single_graph
from serch.agents.tools import create_agent_tools
from serch.cmd.knowledge import open_knowledge_service
from serch.config import FileStorageSettings, KnowledgeSettings, ModelSettings, Settings
from serch.infrastructure.llm.openrouter import create_chat_model


async def ask(project_id: UUID, question: str) -> None:
    """Answer a question about a project in the terminal, printing the text as it arrives."""

    model_settings = ModelSettings()
    model = create_chat_model(model_settings.openrouter_api_key, model_settings.model_chat)

    graph_input = {
        "messages": [
            {
                "role": "user",
                "content": question,
            }
        ]
    }

    async with (
        AsyncConnectionPool(Settings().database_url, min_size=1, max_size=1, open=False) as pool,
        open_knowledge_service(
            pool, model_settings, KnowledgeSettings(), FileStorageSettings()
        ) as knowledge_service,
    ):
        tools = create_agent_tools(project_id, knowledge_service)
        graph = build_single_graph(model, tools)

        async for part in graph.astream(graph_input, stream_mode="messages", version="v2"):
            chunk, _ = part["data"]

            if isinstance(chunk, AIMessageChunk):
                print(chunk.text, end="", flush=True)

    print()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit('usage: uv run scripts/ask.py <project ID> "<question>"')

    asyncio.run(ask(UUID(sys.argv[1]), sys.argv[2]))
