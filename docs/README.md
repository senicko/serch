# serch documentation

serch is a web app for researching a collection of documents. A user creates a project, uploads PDFs to it and asks questions in chats. Agents search and read the documents, and answer with citations that open the cited place in the PDF.

These pages describe the code as it is. What is only planned is in [the roadmap](roadmap.md) and nowhere else. To install and start serch, see [the main README](../README.md). [AGENTS.md](../AGENTS.md) defines the terms used here, such as run, job and chunk.

## Pages

| Page                              | Answers                                                                              |
| --------------------------------- | ------------------------------------------------------------------------------------ |
| [Architecture](architecture.md)   | Which processes and stores exist, how the code is layered, which patterns it repeats |
| [Runs](runs.md)                   | How a question becomes an answer, and how that survives crashes and reloads          |
| [Agents](agents.md)               | Workflows, tools, limits, AG-UI events, citations and chat titles                    |
| [Documents](documents.md)         | Upload, ingestion, search and deletion                                               |
| [Client](client.md)               | Routes, features, state, the live view of a run, panes                               |
| [HTTP API](http-api.md)           | Login, every route, input rules and errors                                           |
| [Data model](data-model.md)       | Tables, statuses, and what is kept in S3, LanceDB and Redis                          |
| [Configuration](configuration.md) | Settings, time limits and size limits, checks in CI                                  |
| [Decisions](decisions.md)         | Why it is built this way, and what each choice costs                                 |
| [Tests](tests.md)                 | What is worth testing, and how                                                       |
| [Roadmap](roadmap.md)             | What is not built yet                                                                |

Read Architecture first, then Runs. After that, open the page of the part you want to change.

## From a feature to its code

Backend paths are relative to [backend/src/serch/](../backend/src/serch), client paths to [client/src/](../client/src).

| Feature             | Route                           | Rules                                                                  | Storage and libraries                                                                                                                                                              | Client                                                    |
| ------------------- | ------------------------------- | ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| Login and sessions  | [`transport/http/auth.py`]      | [`application/auth/`](../backend/src/serch/application/auth)           | [`postgres/auth.py`](../backend/src/serch/infrastructure/persistence/postgres/auth.py), [`email/smtp.py`](../backend/src/serch/infrastructure/email/smtp.py)                       | [`features/auth/`](../client/src/features/auth)           |
| Projects and chats  | [`transport/http/projects.py`]  | [`application/projects/`](../backend/src/serch/application/projects)   | [`postgres/projects.py`](../backend/src/serch/infrastructure/persistence/postgres/projects.py)                                                                                     | [`features/projects/`](../client/src/features/projects)   |
| Questions and runs  | [`transport/http/runs.py`]      | [`application/runs/`](../backend/src/serch/application/runs)           | [`postgres/runs.py`](../backend/src/serch/infrastructure/persistence/postgres/runs.py), [`redis/event_log.py`](../backend/src/serch/infrastructure/persistence/redis/event_log.py) | [`features/chat/`](../client/src/features/chat)           |
| Upload and deletion | [`transport/http/documents.py`] | [`application/documents/`](../backend/src/serch/application/documents) | [`postgres/documents.py`](../backend/src/serch/infrastructure/persistence/postgres/documents.py), [`storage/s3.py`](../backend/src/serch/infrastructure/storage/s3.py)             | [`features/documents/`](../client/src/features/documents) |
| Ingestion           | None, it is a job               | [`application/ingestion/`](../backend/src/serch/application/ingestion) | [`postgres/ingestion.py`](../backend/src/serch/infrastructure/persistence/postgres/ingestion.py), [`parsing/`](../backend/src/serch/infrastructure/parsing)                        | Status in the list of documents                           |
| Search and reading  | None, agents use it             | [`application/knowledge/`](../backend/src/serch/application/knowledge) | [`lancedb/chunks.py`](../backend/src/serch/infrastructure/persistence/lancedb/chunks.py), [`llm/embeddings.py`](../backend/src/serch/infrastructure/llm/embeddings.py)             | Steps in the chat                                         |
| Agents              | None, they are jobs             | [`agents/`](../backend/src/serch/agents)                               | [`llm/openrouter.py`](../backend/src/serch/infrastructure/llm/openrouter.py), [`postgres/checkpoints.py`](../backend/src/serch/infrastructure/persistence/postgres/checkpoints.py) | Steps in the chat                                         |
| Background jobs     | None                            | [`application/outbox/`](../backend/src/serch/application/outbox)       | [`postgres/outbox.py`](../backend/src/serch/infrastructure/persistence/postgres/outbox.py), [`queue/dramatiq.py`](../backend/src/serch/infrastructure/queue/dramatiq.py)           | None                                                      |
| Panes and tabs      | None                            | None                                                                   | Local storage of the browser                                                                                                                                                       | [`features/workspace/`](../client/src/features/workspace) |

[`transport/http/auth.py`]: ../backend/src/serch/transport/http/auth.py
[`transport/http/projects.py`]: ../backend/src/serch/transport/http/projects.py
[`transport/http/runs.py`]: ../backend/src/serch/transport/http/runs.py
[`transport/http/documents.py`]: ../backend/src/serch/transport/http/documents.py

## Keeping these pages true

- Change the page in the same commit as the behaviour it describes.
- Name files, classes and functions, but not line numbers.
- Put a limit or a duration into [Configuration](configuration.md) with the constant that holds it.
- Move an entry out of [the roadmap](roadmap.md) once it is built.
