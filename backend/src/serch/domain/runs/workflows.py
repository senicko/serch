from serch.domain.runs.models import Workflow

SINGLE = Workflow("single", 1)
"""One agent with tools."""

RESEARCH = Workflow("research", 1)
"""A coordinator that can give parts of the question to researchers."""

WORKFLOWS = {workflow.name: workflow for workflow in (SINGLE, RESEARCH)}
"""The version of each workflow that new runs use, by name."""

DEFAULT_WORKFLOW = RESEARCH
