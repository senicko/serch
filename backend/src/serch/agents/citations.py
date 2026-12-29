import re
from collections.abc import Iterable

from serch.domain.knowledge.chunk_ids import ChunkId

SHORT_ID = r"[0-9a-f]{8}-[0-9]+"

CITED_IDS = re.compile(rf"\[\s*{SHORT_ID}(?:\s*[,;]\s*{SHORT_ID})*\s*\]")
"""Matches the short forms of one or more chunk IDs in square brackets."""


class CitationFinder:
    """Finds the citations in texts of agents, and leaves out chunks that no agent has read."""

    def __init__(self) -> None:
        self._read_chunk_ids: dict[str, str] = {}
        """The IDs of the chunks that agents have read, by their short form."""

    def add_read_chunks(self, chunk_ids: Iterable[str]) -> None:
        """Allow chunks to be cited from now on, because a tool has shown them to an agent."""

        for chunk_id in chunk_ids:
            self._read_chunk_ids[ChunkId.parse(chunk_id).short_form] = chunk_id

    def find_citations(self, text: str) -> list[str]:
        """Return the IDs of the cited chunks in the order of their first citation."""

        short_ids = [
            short_id
            for citation in CITED_IDS.findall(text)
            for short_id in re.findall(SHORT_ID, citation)
        ]

        return [
            self._read_chunk_ids[short_id]
            for short_id in dict.fromkeys(short_ids)
            if short_id in self._read_chunk_ids
        ]
