# Architecture

serch is one Python codebase started as four kinds of process, plus a React client. This page explains the processes, the stores, the layers of the code and the patterns that every part repeats.

## Processes

```mermaid
flowchart TB
    browser["Browser"]
    api["API"]
    relay["Relay"]
    worker["Worker"]
    ingestion["Ingestion worker"]
    openrouter["OpenRouter"]
    postgres[("Postgres")]
    redis[("Redis")]
    s3[("S3: files and LanceDB")]

    browser <-->|"HTTP, events over SSE"| api
    browser <-->|"PDFs, through signed links"| s3
    api -->|"changes and outbox messages"| postgres
    postgres -->|"outbox messages"| relay
    relay -->|"jobs"| redis
    redis -->|"run and title jobs"| worker
    redis -->|"ingestion jobs"| ingestion
    worker -->|"events of runs"| redis
    redis -->|"events of runs"| api
    worker -->|"answers, checkpoints"| postgres
    worker -->|"search"| s3
    ingestion -->|"status"| postgres
    ingestion -->|"text and chunks"| s3
    worker --> openrouter
    ingestion --> openrouter
```

| Process          | Entry point                                                             | Job                                                                                        |
| ---------------- | ----------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| API              | [cmd/server.py](../backend/src/serch/cmd/server.py)                     | Checks and saves requests, forwards the events of runs to browsers                         |
| Relay            | [cmd/relay.py](../backend/src/serch/cmd/relay.py)                       | Moves jobs from Postgres to Redis, sweeps stuck runs and documents, deletes what is unused |
| Worker           | [cmd/worker.py](../backend/src/serch/cmd/worker.py)                     | Runs the agents and writes the titles of chats                                             |
| Ingestion worker | [cmd/ingestion_worker.py](../backend/src/serch/cmd/ingestion_worker.py) | Reads documents and makes them searchable                                                  |
| Client           | [main.tsx](../client/src/main.tsx)                                      | The website                                                                                |

Slow work never happens inside a web request. Closing the browser or restarting the API does not end a run.

The ingestion worker is separate because parsing keeps the CPU busy. It could otherwise stop runs from renewing their leases. It also has a child process of its own, [described with the parser](documents.md#parsing).

## Stores

| Store                        | Holds                                                            | If it is lost                                                                      |
| ---------------------------- | ---------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| Postgres, schema `public`    | Users, projects, chats, messages, runs, documents, outbox        | Cannot be recovered                                                                |
| Postgres, schema `langgraph` | Checkpoints of graph threads                                     | Unfinished runs start over. Answers are safe                                       |
| S3                           | Uploaded PDFs, what was read from them, and the files of LanceDB | The PDFs cannot be recovered                                                       |
| LanceDB, inside S3           | Chunks and their vectors                                         | Can be built again from the stored chunks, but there is no command for it          |
| Redis                        | Job queues and the live events of runs                           | The relay queues unfinished work again. Only live details of current runs are lost |

**Postgres decides what is true.** Redis carries jobs and events, checkpoints hold the working memory of agents, and LanceDB finds chunks. None of them says whether a run has ended or a document can be searched. [Data model](data-model.md) has the details.

## Layers of the backend

Code is grouped by layer first, then by subject. Solid arrows are imports. The dotted arrow shows classes that match a Protocol without inheriting from it.

```mermaid
flowchart TB
    server["cmd/server.py"]
    processes["cmd/relay.py, cmd/worker.py,<br/>cmd/ingestion_worker.py"]
    transport["transport/http<br/>routes, input, status codes"]
    dependencies["dependencies.py<br/>chooses classes for the API"]
    agents["agents<br/>graphs, tools, executor"]
    infrastructure["infrastructure<br/>Postgres, Redis, S3, LanceDB, Docling, OpenRouter"]
    application["application<br/>services and the Protocols they need"]
    domain["domain<br/>models and errors"]

    server --> transport
    transport --> dependencies
    dependencies --> infrastructure
    dependencies --> application
    processes --> agents
    processes --> infrastructure
    agents --> application
    infrastructure --> domain
    infrastructure -.->|"matches the Protocols"| application
    application --> domain
```

| Layer                                                   | Contains                                                     | Must not                           |
| ------------------------------------------------------- | ------------------------------------------------------------ | ---------------------------------- |
| [`transport/http`](../backend/src/serch/transport/http) | Controllers: input, status codes, cookies, JSON              | Contain rules or SQL               |
| [`application`](../backend/src/serch/application)       | `service.py` with rules, `ports.py` with Protocols, sweepers | Know HTTP, SQL or any library here |
| [`domain`](../backend/src/serch/domain)                 | Frozen dataclasses, statuses, errors                         | Import any other layer             |
| [`infrastructure`](../backend/src/serch/infrastructure) | One implementation of each Protocol, grouped by technology   | Contain rules                      |
| [`agents`](../backend/src/serch/agents)                 | Everything that uses LangGraph and LangChain                 | Import `infrastructure`            |

`agents` has no Protocols around graphs, checkpointers and chat models, because LangChain's own types already are that interface. AG-UI's event types are used directly in `application/runs`, `agents` and the event log.

Import Linter enforces these rules in CI. The four contracts are at the end of [pyproject.toml](../backend/pyproject.toml).

### Where objects are created

Services receive what they need through their constructor. Each process has one place that chooses the real classes.

| Process          | Place                                                                                                            |
| ---------------- | ---------------------------------------------------------------------------------------------------------------- |
| API              | [dependencies.py](../backend/src/serch/dependencies.py). Routes ask for an alias such as `RunServiceDep`         |
| Worker           | `open_chat_job_executors` in [cmd/worker.py](../backend/src/serch/cmd/worker.py)                                 |
| Ingestion worker | `open_ingestion_service` in [cmd/ingestion_worker.py](../backend/src/serch/cmd/ingestion_worker.py)              |
| Relay            | `run_relay` in [cmd/relay.py](../backend/src/serch/cmd/relay.py)                                                 |
| Both workers     | `open_knowledge_service` in [cmd/knowledge.py](../backend/src/serch/cmd/knowledge.py) opens what searching needs |

Connections are opened once per process and on its event loop. In the API they are dependencies with `scope="lifespan"`. In the workers, `ExecutorLifespan` in [queue/dramatiq.py](../backend/src/serch/infrastructure/queue/dramatiq.py) opens them before the first job.

### Protocols and implementations

| Protocol                 | Defined in                                                                | Implementation                          |
| ------------------------ | ------------------------------------------------------------------------- | --------------------------------------- |
| `*UnitOfWork`, `*Repo`   | `application/*/ports.py`                                                  | `Postgres*`                             |
| `Mailer`                 | [auth/ports.py](../backend/src/serch/application/auth/ports.py)           | `SmtpMailer`                            |
| `EventLog`               | [runs/ports.py](../backend/src/serch/application/runs/ports.py)           | `RedisEventLog`                         |
| `JobQueue`               | [outbox/ports.py](../backend/src/serch/application/outbox/ports.py)       | `DramatiqJobQueue`                      |
| `FileStorage`            | [files/ports.py](../backend/src/serch/application/files/ports.py)         | `S3FileStorage`                         |
| `DocumentParser`         | [ingestion/ports.py](../backend/src/serch/application/ingestion/ports.py) | `DoclingDocumentParser`                 |
| `Embedder`, `ChunkIndex` | [knowledge/ports.py](../backend/src/serch/application/knowledge/ports.py) | `OpenRouterEmbedder`, `LanceChunkIndex` |

There is one implementation of each. Tests mock the Protocol or use the real one.

## Patterns that repeat

### Unit of work

A unit of work is one Postgres transaction with the repositories that share it. Nothing is saved without `commit()`.

```python
async with self.unit_of_work() as uow:
    await uow.run_repo.add_message(run, "user", question)
    await uow.outbox_repo.add_message(RunJob(run_id=run.id))
    await uow.commit()
```

- A service opens a new one for each operation. The base class is in [unit_of_work.py](../backend/src/serch/infrastructure/persistence/postgres/unit_of_work.py).
- Repositories contain SQL and never commit.
- Email, Redis, S3, LanceDB and models are never called inside one, because they cannot be rolled back and would hold a connection while they wait.

### Outbox

A service that needs background work saves an outbox message in the same transaction as its change. The relay then adds the job to the queue. So a change and its job are saved together or not at all.

```mermaid
sequenceDiagram
    participant S as Service
    participant P as Postgres
    participant R as Relay
    participant Q as Redis
    participant W as Worker
    S->>P: One transaction: change and outbox message
    P-->>R: NOTIFY after the commit
    R->>P: Claim messages for 30 seconds, commit
    R->>Q: Add the jobs
    R->>P: Delete the messages, commit
    Q->>W: Deliver a job
    W->>P: Claim the run or document
```

| Job            | Written by                                                          | Queue         | Done by                                                                                             |
| -------------- | ------------------------------------------------------------------- | ------------- | --------------------------------------------------------------------------------------------------- |
| `RunJob`       | `start_chat`, `start_run`, `release_run`, the run sweeper           | `runs`        | `LangGraphRunExecutor` in [executor.py](../backend/src/serch/agents/executor.py)                    |
| `ChatTitleJob` | `start_chat`                                                        | `chat-titles` | `ChatTitleWriter` in [chat_titles.py](../backend/src/serch/agents/chat_titles.py)                   |
| `IngestionJob` | `finish_upload`, a stopping ingestion worker, the ingestion sweeper | `ingestion`   | `IngestionService` in [ingestion/service.py](../backend/src/serch/application/ingestion/service.py) |

- **Delivery is at least once.** If the relay dies between adding a job and deleting its message, the job arrives twice. Every job is safe to run twice.
- A message holds a job name and an ID, never content.
- The relay wakes on `NOTIFY` and also looks every five seconds. Several relays can run side by side, because they claim with `FOR UPDATE SKIP LOCKED`.
- The order of jobs is not guaranteed.

Code: [outbox/service.py](../backend/src/serch/application/outbox/service.py), [postgres/outbox.py](../backend/src/serch/infrastructure/persistence/postgres/outbox.py), [queue/dramatiq.py](../backend/src/serch/infrastructure/queue/dramatiq.py).

### Lease and attempt

Dramatiq only delivers jobs. Postgres decides who works on a run or document.

1. A worker claims a `queued` row. One `UPDATE` sets a lease and raises `attempt`.
2. It renews the lease while it works.
3. Every later change requires the same `attempt`, so a worker that wakes up too late cannot save anything.
4. If the lease expires, the sweeper queues the row again.

Runs and documents both work this way, with different durations. See [Configuration](configuration.md#time-limits).

### Sweepers

The outbox guarantees that a job reaches Redis, not that it is finished. The relay therefore repeats these tasks:

| Task                                                                     | Interval  | Code                                                                                                       |
| ------------------------------------------------------------------------ | --------- | ---------------------------------------------------------------------------------------------------------- |
| Cancel, fail or queue again the runs that no worker is working on        | 5 seconds | `RunSweeperService` in [runs/sweeper.py](../backend/src/serch/application/runs/sweeper.py)                 |
| Fail or queue again the documents that no worker is working on           | 5 seconds | `IngestionSweeperService` in [ingestion/sweeper.py](../backend/src/serch/application/ingestion/sweeper.py) |
| Delete unfinished uploads, and the files and chunks of deleted documents | 1 minute  | `DocumentSweeperService` in [documents/sweeper.py](../backend/src/serch/application/documents/sweeper.py)  |
| Delete checkpoints that no run will continue from                        | 1 hour    | `RunSweeperService`                                                                                        |

### Keeping two stores together

| Change            | Other store  | How they stay together                                                                            |
| ----------------- | ------------ | ------------------------------------------------------------------------------------------------- |
| Start work        | Redis queue  | Outbox                                                                                            |
| End a run         | Redis Stream | Postgres first. The API sends the last event itself if it is missing                              |
| Upload a file     | S3           | The row first, as `uploading`. It becomes `queued` once the API has seen the file                 |
| Save chunks       | LanceDB      | One write replaces all chunks of a document. The status changes last                              |
| Delete a document | S3, LanceDB  | The ID goes into `document_deletions` in the same transaction. The sweeper deletes the rest later |
| Send a login code | Email        | Sent after the commit. If it fails, the user sees an error and asks for a new code                |

## The repository

```text
backend/
  src/serch/          the Python package described above
  db/migrations/      SQL applied by dbmate
  db/schema.sql       the resulting structure, checked in CI
  scripts/            migrate.sh, and ask.py and search.py for the terminal
  tests/unit/         no services needed
  tests/integration/  real Postgres, Redis, SeaweedFS and Mailpit
client/
  src/                the React app
  tests/              mirrors src
recorded-streams/     event streams that backend and client tests share
docs/                 these pages
scripts/dev.sh        starts everything in a Rex terminal
compose.yaml          local Postgres, Redis, SeaweedFS and Mailpit
```
