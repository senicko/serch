class UnreadableDocumentError(Exception):
    """The document is damaged, protected by a password or could not be read completely."""


class DocumentWithoutTextError(Exception):
    """The document contains no text, for example because its pages are scanned images."""


class ParsingTimedOutError(Exception):
    """Reading the document took longer than it may take."""


class DocumentLostError(Exception):
    """The document was deleted or another worker has claimed it, so its worker must stop."""
