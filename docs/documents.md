# Documents

A document is a PDF in a project. This page follows it from the upload through ingestion to search, and to its deletion. How agents use documents is in [Agents](agents.md#tools).

```mermaid
flowchart LR
    upload["Upload to S3"] --> parse["Parse with Docling"] --> chunk["Split into chunks"] --> embed["Embed"] --> store["Store in LanceDB"] --> searchable(["searchable"])
```

## Code

| Part                         | Code                                                                                                                                                                                          |
| ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Routes                       | [transport/http/documents.py](../backend/src/serch/transport/http/documents.py). The list is in [projects.py](../backend/src/serch/transport/http/projects.py)                                |
| Upload, download, deletion   | `DocumentService` in [application/documents/service.py](../backend/src/serch/application/documents/service.py)                                                                                |
| Names and lifetimes of files | [application/documents/files.py](../backend/src/serch/application/documents/files.py)                                                                                                         |
| Ingestion of one document    | `IngestionService` in [application/ingestion/service.py](../backend/src/serch/application/ingestion/service.py)                                                                               |
| Parser process               | `DoclingDocumentParser` in [parsing/docling.py](../backend/src/serch/infrastructure/parsing/docling.py)                                                                                       |
| Reading, cleaning, chunking  | `DoclingReader` in [parsing/docling_reader.py](../backend/src/serch/infrastructure/parsing/docling_reader.py), [parsing/headings.py](../backend/src/serch/infrastructure/parsing/headings.py) |
| Embedding                    | `OpenRouterEmbedder` in [llm/embeddings.py](../backend/src/serch/infrastructure/llm/embeddings.py)                                                                                            |
| Search and reading           | `KnowledgeService` in [application/knowledge/service.py](../backend/src/serch/application/knowledge/service.py)                                                                               |
| Chunk index                  | `LanceChunkIndex` in [lancedb/chunks.py](../backend/src/serch/infrastructure/persistence/lancedb/chunks.py)                                                                                   |
| Files                        | `S3FileStorage` in [storage/s3.py](../backend/src/serch/infrastructure/storage/s3.py)                                                                                                         |
| Client                       | [features/documents/](../client/src/features/documents), [upload-document.ts](../client/src/features/documents/upload-document.ts)                                                            |

## Upload

The browser sends the file straight to S3, so the API never holds it in memory.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant P as Postgres
    participant S as S3
    B->>A: POST /projects/{id}/documents with name, size and SHA-256
    A->>P: Save the document as uploading
    A-->>B: Signed link, valid for 15 minutes
    B->>S: PUT the file
    B->>A: POST /documents/{id}/complete
    A->>S: Read the size and the first bytes
    A->>P: Set queued and save an outbox message
    A-->>B: 202 with the document
```

- The size and the hash are part of the signed link, so S3 refuses any other file.
- The API does not trust the browser. It checks the size and looks for `%PDF-` in the first 1,024 bytes. If the file is not a PDF, the document is deleted and the answer is `422`.
- A file is in a project only once, by its hash. Sending the same file again resumes an unfinished upload. If the file has already arrived, `upload` is null and the client says so.
- An upload that is not finished within a day is deleted.
- A file may have up to 50 MB.

## Status

```mermaid
stateDiagram-v2
    [*] --> uploading
    uploading --> queued: the file has arrived
    queued --> processing: a worker claims it
    processing --> queued: the worker died, stopped or has to wait
    processing --> searchable
    processing --> failed
    searchable --> [*]
    failed --> [*]
```

The status `complete` exists for documents whose facts are extracted, which is [not built](roadmap.md#facts-and-the-subject-graph). Nothing sets it yet.

| `error_code`          | Meaning                                                        |
| --------------------- | -------------------------------------------------------------- |
| `unreadable-document` | The file is damaged, protected or could not be read completely |
| `no-text`             | The file has no text, for example because it is scanned        |
| `parsing-timed-out`   | Parsing took longer than 15 minutes                            |
| `too-many-attempts`   | The third worker died while working on it                      |

The client asks for the list every three seconds while a document is `queued` or `processing`. To try a failed document again, the user deletes it and uploads it again.

## Ingestion

One job does all steps. → `IngestionService.ingest_document`

1. **Claim** the document with a lease of one minute, renewed every ten seconds.
2. **Parse**, unless `chunks.json` already exists from an earlier attempt. Save `parsed.json`, then `chunks.json`.
3. **Embed** the chunks, 32 in one request.
4. **Store** chunks and vectors in LanceDB. One write replaces all chunks of the document.
5. **Set the status** to `searchable`, or to `failed` with the reason.

Every step can run twice with the same result.

| What happens                                        | What follows                                                                                               |
| --------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| The file cannot be read                             | The document fails at once                                                                                 |
| S3 or OpenRouter is unavailable                     | The document goes back to `queued`. The sweeper adds a new job after five minutes, for as long as it takes |
| The worker is stopped                               | The document goes back to `queued` with a new job                                                          |
| The worker is killed                                | The lease expires, and the sweeper queues the document again                                               |
| Three workers have claimed it and the last one dies | The document fails with `too-many-attempts`                                                                |
| The document is deleted meanwhile                   | The worker notices it when it renews the lease and stops                                                   |

### Parsing

Docling runs in a child process of the ingestion worker. The process can be killed when it takes too long, and the worker survives when it crashes. It loads its models once, which needs gigabytes of memory.

What `DoclingReader` changes in the result:

- **Text inside figures is dropped**, but captions stay.
- **Hidden text is dropped.** Some drawing programs hide source code in a figure. It is recognized because it is far too dense for its area.
- **Heading levels come from their numbers,** so 2.1 belongs to 2. Headings without a number stand alone.
- **Chunks of the bibliography are marked**, so that search leaves them out.
- Formulas are plain characters, not LaTeX. OCR is off.

### Chunks

A chunk follows the sections of the document and has at most 2,000 characters, about 500 tokens. The class is `Chunk` in [domain/ingestion/models.py](../backend/src/serch/domain/ingestion/models.py).

| Field             | Meaning                                                                                       |
| ----------------- | --------------------------------------------------------------------------------------------- |
| `position`        | Place in the reading order, starting at 0. Part of the chunk ID                               |
| `headings`        | The section, after the sections around it                                                     |
| `text`            | The text, with tables as Markdown                                                             |
| `regions`         | Rectangles on the pages, as fractions of the page size. The client marks a citation with them |
| `is_bibliography` | Whether it belongs to the list of cited works                                                 |

## Search and reading

Search is hybrid. Vectors find text with a similar meaning, and full-text search finds exact words. → `LanceChunkIndex.search_chunks`

1. Postgres lists the documents of the project that can be searched. A deleted or half-saved document is never found, even while its chunks still exist.
2. The question is embedded with the same model as the chunks.
3. Both searches run at once over these documents, without bibliographies. Each finds four times as many chunks as needed.
4. Reciprocal rank fusion joins both rankings. A chunk that ranks high in both comes first.

- Headings are embedded and searched together with the text.
- There is one table for each embedding model, for all projects. Its name contains the model.
- There is no vector index. The search compares every chunk of the project, which is exact.
- Full-text search uses LanceDB's default settings, which are made for English. Other languages are found by meaning and by exactly the same words.
- The table is optimized after every document, which keeps searches fast.

`read_document` and `get_document_outline` read chunks by their position and include the bibliography.

To try a search in the terminal, use [scripts/search.py](../backend/scripts/search.py).

## Deletion

Deleting a document removes its row at once. Its ID goes into `document_deletions`, and the relay deletes the files and chunks 75 minutes later. An upload link could still be used until then, and a job under way could bring the content back.

LanceDB keeps deleted rows in its files until a later optimization, which removes versions that are older than a day.

A project that contains documents cannot be deleted. The API answers `409`.

## Limits

- **Scanned PDFs are refused**, because OCR is off.
- **A complicated table header can be read wrongly.**
- **Changing the embedding model hides all documents from search** until they are ingested again. There is no command for it.
