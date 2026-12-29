from uuid import UUID

from langchain_core.tools import BaseTool

from serch.agents.tools.dates import count_days_between, get_current_time
from serch.agents.tools.documents import create_document_tools
from serch.application.knowledge.service import KnowledgeService


def create_agent_tools(project_id: UUID, knowledge_service: KnowledgeService) -> list[BaseTool]:
    """Create the tools of every agent that works on a question about a project."""

    return [
        *create_document_tools(project_id, knowledge_service),
        get_current_time,
        count_days_between,
    ]
