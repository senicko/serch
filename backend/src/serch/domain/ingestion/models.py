from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class DocumentClaim:
    """The right of one worker to ingest a document until its lease expires."""

    document_id: UUID
    attempt: int
    """How many workers have claimed the document so far, including this one."""


@dataclass(frozen=True)
class Region:
    """
    A rectangle on a page that contains text.

    The edges are fractions of the page size, measured from the top left corner.
    """

    page_number: int
    """Number of the page, starting at 1."""
    left: float
    top: float
    right: float
    bottom: float


@dataclass(frozen=True)
class Chunk:
    """A piece of a document that can be searched."""

    position: int
    """Place in the reading order of the document, starting at 0."""
    headings: list[str]
    """The section that contains the chunk, after the sections around it."""
    text: str
    regions: list[Region]
    """Where the text is on the pages."""
    is_bibliography: bool
    """Whether the chunk belongs to the list of cited works."""

    @property
    def searchable_text(self) -> str:
        """The text after its headings, which often name what the text only refers to."""

        return "\n".join([*self.headings, self.text])

    @property
    def page_numbers(self) -> list[int]:
        """The pages that contain the text, in ascending order."""

        return sorted({region.page_number for region in self.regions})


@dataclass(frozen=True)
class ParsedDocument:
    """What was read from a document."""

    content: bytes
    """The text with its structure, from which chunks can be made again."""
    chunks: list[Chunk]
