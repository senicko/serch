import re
from dataclasses import dataclass
from typing import Self
from uuid import UUID

CHUNK_ID = re.compile(
    r"(?P<document_id>[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})-(?P<position>[0-9]{1,9})"
)


@dataclass(frozen=True)
class ChunkId:
    """Names a chunk of any document, such as `0197b5a0-0000-7000-8000-0000a1b2c3d4-12`."""

    document_id: UUID
    position: int
    """Position of the chunk in the document."""

    def __str__(self) -> str:
        return f"{self.document_id}-{self.position}"

    @property
    def short_form(self) -> str:
        """
        The end of the ID, such as `a1b2c3d4-12`, which a model can copy without mistakes.

        It is only unique among the few chunks that one chat deals with.
        """

        return str(self)[-len(f"a1b2c3d4-{self.position}") :]

    @classmethod
    def parse(cls, text: str) -> Self:
        """
        Return the ID that was turned into text.

        Raises:
            ValueError: The text is not the ID of a chunk.
        """

        match = CHUNK_ID.fullmatch(text)
        if match is None:
            raise ValueError("Not the ID of a chunk")

        return cls(UUID(match["document_id"]), int(match["position"]))
