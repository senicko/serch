from collections.abc import Callable
from io import BytesIO
from typing import Any

from docling.datamodel.base_models import ConversionStatus, DocumentStream, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling_core.transforms.chunker.hierarchical_chunker import (
    ChunkingDocSerializer,
    ChunkingSerializerProvider,
)
from docling_core.transforms.chunker.hybrid_chunker import HybridChunker
from docling_core.transforms.chunker.tokenizer.base import BaseTokenizer
from docling_core.transforms.serializer.markdown import MarkdownTableSerializer
from docling_core.types.doc import DocItem, DoclingDocument, TextItem
from docling_core.types.doc.labels import DocItemLabel

from serch.domain.ingestion.errors import UnreadableDocumentError
from serch.domain.ingestion.models import Chunk, ParsedDocument, Region
from serch.infrastructure.parsing.headings import build_heading_paths, is_bibliography_heading

MAX_CHUNK_LENGTH = 2000
"""Characters in the longest chunk with its heading, which are about 500 tokens."""

MAX_TEXT_DENSITY = 0.15
"""
Characters per square point of the densest text that a person could read.

The text of a paper has about 0.03. Drawing programs hide their source code in figures, and its
density is above 0.3.
"""


class CharacterCounter(BaseTokenizer):
    """Measures the length of a chunk in characters."""

    def count_tokens(self, text: str) -> int:
        return len(text)

    def get_max_tokens(self) -> int:
        return MAX_CHUNK_LENGTH

    def get_tokenizer(self) -> Callable[[str], int]:
        return len


class MarkdownTableSerializerProvider(ChunkingSerializerProvider):
    """Writes the tables in chunks as Markdown."""

    def get_serializer(self, doc: DoclingDocument) -> ChunkingDocSerializer:
        serializer = ChunkingDocSerializer(doc=doc, table_serializer=MarkdownTableSerializer())
        serializer.params = serializer.params.model_copy(update={"compact_tables": True})

        return serializer


class DoclingReader:
    """Reads PDF files with Docling. Every call blocks, for large files for minutes."""

    def __init__(self) -> None:
        """Load the models. The first call on a computer downloads about 500 MB."""

        options = PdfPipelineOptions(do_ocr=False, do_table_structure=True)

        self._converter = DocumentConverter(
            allowed_formats=[InputFormat.PDF],
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=options),
            },
        )
        self._converter.initialize_pipeline(InputFormat.PDF)
        self._chunker = HybridChunker(
            tokenizer=CharacterCounter(),
            serializer_provider=MarkdownTableSerializerProvider(),
        )

    def read(self, content: bytes) -> ParsedDocument:
        """
        Read the text of a PDF and split it into chunks.

        Raises:
            UnreadableDocumentError: The file could not be read completely.
        """

        stream = DocumentStream(name="document.pdf", stream=BytesIO(content))
        result = self._converter.convert(stream, raises_on_error=False)
        if result.status != ConversionStatus.SUCCESS:
            raise UnreadableDocumentError

        document = result.document
        delete_unreadable_text(document)
        restore_formulas(document)

        return ParsedDocument(document.model_dump_json().encode(), self._split(document))

    def _split(self, document: DoclingDocument) -> list[Chunk]:
        headings = [
            item.text for item in document.texts if item.label == DocItemLabel.SECTION_HEADER
        ]
        heading_paths = build_heading_paths(headings)
        chunks: list[Chunk] = []

        for docling_chunk in self._chunker.chunk(document):
            meta: Any = docling_chunk.meta
            heading = meta.headings[-1] if meta.headings else None

            chunks.append(
                Chunk(
                    position=len(chunks),
                    headings=heading_paths.get(heading, [heading]) if heading else [],
                    text=docling_chunk.text,
                    regions=find_regions(document, meta.doc_items),
                    is_bibliography=heading is not None and is_bibliography_heading(heading),
                )
            )

        return chunks


def delete_unreadable_text(document: DoclingDocument) -> None:
    """Delete the labels inside figures and text that is too small to be seen."""

    texts: list[DocItem] = [
        text
        for text in document.texts
        if text.label != DocItemLabel.CAPTION and (is_in_picture(text) or is_hidden(text))
    ]

    if texts:
        document.delete_items(node_items=[*texts])


def is_in_picture(text: TextItem) -> bool:
    return text.parent is not None and text.parent.cref.startswith("#/pictures/")


def is_hidden(text: TextItem) -> bool:
    """Return whether a text has no room on the page for people to read it."""

    if not text.prov:
        return False

    area = sum(source.bbox.width * source.bbox.height for source in text.prov)

    return len(text.text or text.orig) > area * MAX_TEXT_DENSITY


def restore_formulas(document: DoclingDocument) -> None:
    """Use the plain characters of formulas, which Docling does not turn into LaTeX here."""

    for text in document.texts:
        if text.label == DocItemLabel.FORMULA and not text.text:
            text.text = text.orig


def find_regions(document: DoclingDocument, items: list[DocItem]) -> list[Region]:
    """Return where items are on the pages, in reading order."""

    regions: list[Region] = []

    for item in items:
        for source in item.prov:
            size = document.pages[source.page_no].size
            box = source.bbox.to_top_left_origin(size.height)

            regions.append(
                Region(
                    page_number=source.page_no,
                    left=round(box.l / size.width, 4),
                    top=round(box.t / size.height, 4),
                    right=round(box.r / size.width, 4),
                    bottom=round(box.b / size.height, 4),
                )
            )

    return regions
