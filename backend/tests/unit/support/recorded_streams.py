import json
import os
from collections.abc import Sequence
from pathlib import Path

from ag_ui.core import BaseEvent

from serch.application.runs.events import dump_event
from serch.domain.runs.models import RunEvent

RECORDED_STREAMS = Path(__file__).parents[4] / "recorded-streams"
UPDATE_COMMAND = (
    "UPDATE_RECORDED_STREAMS=1 uv run pytest tests/unit/agents/test_recorded_streams.py"
)


def check_recorded_stream(name: str, events: Sequence[BaseEvent]) -> None:
    """
    Check that events are the ones in `recorded-streams/<name>.jsonl`, apart from generated IDs.

    With `UPDATE_RECORDED_STREAMS` in the environment, write the file first.
    """

    path = RECORDED_STREAMS / f"{name}.jsonl"
    actual = replace_generated_ids([dump_event(event) for event in events])

    if "UPDATE_RECORDED_STREAMS" in os.environ:
        path.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in actual))

    recorded = [json.loads(line) for line in path.read_text().splitlines()]
    assert actual == recorded, f"If this change is intended, run: {UPDATE_COMMAND}"


def replace_generated_ids(events: list[RunEvent]) -> list[RunEvent]:
    """Number messages and researchers in the order in which they appear."""

    message_ids: dict[str, str] = {}
    researcher_ids: dict[str, str] = {}

    def number_message(message_id: str) -> str:
        base_id, separator, reasoning_number = message_id.partition("-reasoning-")
        number = message_ids.setdefault(base_id, f"m{len(message_ids) + 1}")
        return f"{number}{separator}{reasoning_number}"

    def replace_ids(event: RunEvent) -> RunEvent:
        event = dict(event)

        if event["type"] == "TOOL_CALL_RESULT":
            event["messageId"] = f"{event['toolCallId']}-result"
        elif "messageId" in event:
            event["messageId"] = number_message(event["messageId"])

        if "parentMessageId" in event:
            event["parentMessageId"] = number_message(event["parentMessageId"])

        if "subagentRunId" in event:
            event["subagentRunId"] = researcher_ids.setdefault(
                event["subagentRunId"], f"researcher-{len(researcher_ids) + 1}"
            )

        return event

    return [replace_ids(event) for event in events]
