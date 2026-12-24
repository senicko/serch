from langchain_core.tools import BaseTool

from serch.agents.tools.dates import count_days_between, get_current_time

AGENT_TOOLS: list[BaseTool] = [get_current_time, count_days_between]
"""The tools of every agent that works on a question. Add a new tool here."""
