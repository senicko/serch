import asyncio
import multiprocessing
import signal
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta
from multiprocessing.connection import Connection
from multiprocessing.context import SpawnProcess

from serch.domain.ingestion.errors import ParsingTimedOutError, UnreadableDocumentError
from serch.domain.ingestion.models import ParsedDocument

PARSING_TIME_LIMIT = timedelta(minutes=15)


class ParserProcessError(Exception):
    """The process that reads documents has ended unexpectedly."""


class DoclingDocumentParser:
    """
    Reads one PDF at a time with Docling, in a process of its own.

    The process can be killed if it takes too long. If it crashes, the next call starts a new one.
    """

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._process: SpawnProcess | None = None
        self._connection: Connection | None = None

    async def parse(self, content: bytes) -> ParsedDocument:
        async with self._lock:
            connection = self._connection or await self.start()

            try:
                async with asyncio.timeout(PARSING_TIME_LIMIT.total_seconds()):
                    answer = await asyncio.to_thread(exchange, connection, content)
            except TimeoutError as error:
                await self.stop()
                raise ParsingTimedOutError from error
            except BaseException:
                await self.stop()
                raise

        if answer is None:
            raise UnreadableDocumentError

        return answer

    async def start(self) -> Connection:
        """
        Start the process and wait until it has loaded its models.

        Raises:
            ParserProcessError: The process ended before it was ready.
        """

        context = multiprocessing.get_context("spawn")
        connection, process_connection = context.Pipe()
        process = context.Process(target=run_reader, args=(process_connection,), daemon=True)

        await asyncio.to_thread(process.start)
        process_connection.close()
        self._process, self._connection = process, connection

        try:
            await asyncio.to_thread(receive, connection)
        except BaseException:
            await self.stop()
            raise

        return connection

    async def stop(self) -> None:
        """Kill the process, whatever it is doing."""

        process, self._process, self._connection = self._process, None, None

        if process is not None:
            process.kill()
            await asyncio.to_thread(process.join)


@asynccontextmanager
async def open_docling_document_parser() -> AsyncGenerator[DoclingDocumentParser]:
    """Keep a parser open whose models are loaded."""

    parser = DoclingDocumentParser()
    await parser.start()

    try:
        yield parser
    finally:
        await parser.stop()


def exchange(connection: Connection, content: bytes) -> ParsedDocument | None:
    """
    Send a PDF to the process and wait for what it contains.

    Returns:
        The content, or None if the file is unreadable.

    Raises:
        ParserProcessError: The process has ended.
    """

    try:
        connection.send_bytes(content)
    except OSError as error:
        raise ParserProcessError from error

    return receive(connection)


def receive(connection: Connection) -> ParsedDocument | None:
    """
    Wait for the next answer of the process.

    Raises:
        ParserProcessError: The process has ended.
    """

    try:
        return connection.recv()
    except (EOFError, OSError) as error:
        raise ParserProcessError from error


def run_reader(connection: Connection) -> None:
    """
    Read every PDF that arrives, until the other side closes the connection.

    This is the main function of the process. Only it loads Docling, which takes seconds and
    gigabytes of memory. It ignores Ctrl+C, because the worker decides when it ends.
    """

    signal.signal(signal.SIGINT, signal.SIG_IGN)

    from serch.infrastructure.parsing.docling_reader import DoclingReader

    reader = DoclingReader()
    connection.send(None)

    while True:
        try:
            content = connection.recv_bytes()
        except EOFError:
            return

        try:
            answer = reader.read(content)
        except UnreadableDocumentError:
            answer = None

        connection.send(answer)
