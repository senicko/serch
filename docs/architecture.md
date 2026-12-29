# serch: architecture and learning plan

Users create a project, upload documents such as research papers to it, and open chats in which agents research those documents. `AGENTS.md` defines the terms used here.

Each block below has the same parts: its job, the decision, what we give up, what to read, and a check that you understand it. Read sections 1–4 first, then each block just before building it.

**Built so far** (2026-12-24):

| Part                                                | State                                                                |
| --------------------------------------------------- | -------------------------------------------------------------------- |
| Foundation, code checks, CI                         | Built                                                                |
| Email login, sessions, CORS, problem details        | Built, with a client                                                 |
| Projects and chats                                  | Built, with a client                                                 |
| Runs, outbox, `relay.py`, `worker.py`, event stream | Built. A cancelled or failed run cannot be continued yet             |
| Agents: `single` and `research`, with tools         | Built, with citations. No interrupts or token counts                 |
| Chats with live answers                             | Built, several beside each other in panes                            |
| Documents                                           | Upload, list, delete, reading and a PDF viewer, with a client        |
| File storage                                        | Built, for the uploaded files and what was read from them            |
| Ingestion                                           | Built up to searchable chunks. Facts are missing                     |
| Knowledge                                           | Search and reading are built, and agents use them. Facts are missing |

[How serch answers a question](overview.md) explains the code that exists. Start there if you want to read it.

The goal is to learn how reliable software is built. So we use the production solution from the start wherever a shortcut could lose or corrupt data. Where we do accept a limit, this document says so.

Everything about the parts not yet built is a plan. Two choices shape it: **LangGraph** runs the agents and makes them resumable, and **[AG-UI](https://docs.ag-ui.com/introduction)** is the protocol between agents and browser.

## 1. The shape of the system

One Python codebase, started as three kinds of process:

```mermaid
flowchart TB
    browser["Browser"]
    subgraph web["Web process (FastAPI)"]
        routes["routes"] --> auth["auth, projects"]
        routes --> runs["runs"]
    end
    subgraph redis["Redis"]
        queue[["Job queues: ingestion, runs"]]
        stream[["Event log: one Stream per run"]]
    end
    relay["Relay process"]
    subgraph worker["Worker processes (Dramatiq), one per queue"]
        ingestion["ingestion (Docling)"]
        agents["agents (LangGraph)"]
        llm["llm"]
        ingestion --> llm
        agents --> llm
    end
    subgraph stores["Used by all processes"]
        postgres[("Postgres: app tables, outbox, checkpoints")]
        lancedb[("LanceDB: chunks, vectors")]
    end
    openrouter["OpenRouter"]

    browser -->|HTTP| routes
    stores -->|outbox messages| relay
    relay -->|jobs| queue
    queue --> ingestion
    queue --> agents
    agents -->|AG-UI events| stream
    stream --> runs
    runs -->|AG-UI events over SSE| browser
    llm --> openrouter
    web --> stores
    worker --> stores
```

**Decision: a modular monolith.** Blocks are Python packages with clear boundaries, not network services.

| Option               | You gain                           | You pay                                              |
| -------------------- | ---------------------------------- | ---------------------------------------------------- |
| One unstructured app | Fastest start                      | Everything ends up depending on everything           |
| **Modular monolith** | Clear boundaries, simple debugging | Boundaries need discipline                           |
| Microservices        | Independent deployment             | Network failures, versioned APIs, harder local setup |

The worker is separate because its work is slow, not because it is a different block. The relay moves jobs from Postgres to Redis; section 4 explains why that needs its own process. The worker is started twice, once for ingestion and once for runs, because parsing documents would slow the runs down. A run belongs to the worker, never to an HTTP connection: closing the browser does not stop it.

Read: [Monolith First](https://martinfowler.com/bliki/MonolithFirst.html)

## 2. The blocks and who may call whom

This is a monorepo. Each side keeps its own tools and lockfile, and the root holds only what both share:

```text
backend/       Python: uv, Ruff, ty, pytest
client/        React and TypeScript: pnpm, Vite, Oxlint, Oxfmt
docs/
compose.yaml   local services
```

Inside `backend/`, code is grouped by layer first, then by block:

```text
src/serch/
  domain/            data types and rules; no libraries for storage or HTTP
    auth/ projects/ runs/
  application/       use cases, and Protocols for what they need
    auth/ projects/ runs/ outbox/
  infrastructure/    implementations of those Protocols
    email/ llm/ queue/
    persistence/     postgres/ redis/
  transport/         ways into the app
    http/            FastAPI routes, CORS, request parsing
  agents/            LangGraph graphs, their tools, and the executor that runs them
  config.py          settings, read once at startup
  dependencies.py    chooses the real classes for the web process
  cmd/               entry points, one per process
    server.py        FastAPI
    worker.py        Dramatiq, for runs and the titles of chats
    ingestion_worker.py  Dramatiq, for documents
    relay.py         outbox relay and sweeper
```

Imports point only downwards:

```mermaid
flowchart LR
    server --> transport
    transport --> dependencies
    dependencies --> infrastructure
    worker["workers, relay"] --> infrastructure & agents
    infrastructure & agents --> application
    application --> domain
```

Import Linter checks this in CI. The block still to come, `knowledge`, gets a folder in each layer it needs. `agents` is different: it is one package beside `transport` and `infrastructure`, because it uses LangGraph directly.

`transport` reaches `infrastructure` only through `dependencies.py`. A second rule stops routes from importing a service implementation or `infrastructure` themselves.

| Block       | May use                                      | Must not know about       |
| ----------- | -------------------------------------------- | ------------------------- |
| `runs`      | Redis, projects, AG-UI event types           | FastAPI, LangGraph        |
| `outbox`    | Postgres, `JobQueue`                         | What the jobs do          |
| `ingestion` | knowledge, llm, projects                     | FastAPI, agents           |
| `agents`    | knowledge, llm, LangGraph, AG-UI event types | FastAPI, Redis            |
| `knowledge` | LanceDB, Postgres, an `Embedder` it is given | OpenRouter, agents, chats |
| `llm`       | OpenRouter                                   | everything else           |

The HTTP API is not a block. It is the `transport/http` layer, and it calls services only.

At runtime, `worker.py` takes a job. For a question, it calls the executor in `agents`, which claims the run through `runs`, streams the graph and publishes its events. For a document, `ingestion_worker.py` calls `ingestion`. It also decides which concrete implementations they receive. `agents` reaches Redis only through the `EventLog` port, so it can be tested without Redis or FastAPI.

The layer rules are in `pyproject.toml`; see [Import Linter](https://import-linter.readthedocs.io/en/stable/). Rules between blocks are added as the blocks appear. `domain` and `application` may not import `langgraph`, `langchain`, `deepagents`, `dramatiq` or `lancedb`, and `domain` may not import `ag_ui`. `agents` may not import `infrastructure` or `transport`.

## 3. Data: what lives where

| Store                        | Holds                                                 | If lost                                                                             |
| ---------------------------- | ----------------------------------------------------- | ----------------------------------------------------------------------------------- |
| S3                           | Files of the documents, and what Docling read         | The original files cannot be recovered                                              |
| Postgres, `public` schema    | Users, projects, chats, messages, runs, subject graph | Cannot be fully recovered                                                           |
| Postgres, `langgraph` schema | Agent checkpoints                                     | Unfinished runs cannot continue; answers are safe                                   |
| LanceDB                      | Chunks and vectors                                    | Rebuild from the files                                                              |
| Redis                        | Job queue, live event streams                         | Unfinished runs and documents are queued again from Postgres; live details are lost |

```mermaid
erDiagram
    user ||--o{ project : owns
    project ||--o{ document : contains
    project ||--o{ chat : contains
    chat ||--o{ message : contains
    chat ||--o{ run : contains
    document ||--o{ chunk : "split into (LanceDB)"
    chunk ||--o{ evidence : "quoted by"
    fact ||--|{ evidence : "supported by"
    fact }o--|{ entity : about
```

Four rules:

1. **Documents belong to projects, never to chats.** Every chat in a project sees the same documents.
2. **`project_id` comes from the server.** The LLM can choose what to search for, never which project to search.
3. **Every fact points to its evidence.** A fact without a source chunk is not stored.
4. **Postgres decides what is true about a run.** Redis carries its events, and checkpoints hold its working memory. Neither says whether it finished.

## 4. Design patterns

### Ports and adapters

A **port** is a small interface describing what our code needs. An **adapter** implements it with a particular technology.

```python
# application/knowledge/ports.py: what we need
class ChunkIndex(Protocol):
    async def delete_chunks(self, document_ids: Sequence[UUID]) -> None: ...


# infrastructure/persistence/lancedb/chunks.py: one way to provide it
class LanceChunkIndex:
    def __init__(self, uri: str, storage_options: Mapping[str, str], table_name: str) -> None: ...
    async def delete_chunks(self, document_ids: Sequence[UUID]) -> None: ...
```

`LanceChunkIndex` does not inherit from `ChunkIndex`. With `Protocol`, matching methods are enough, and ty checks the match.

**Decision: the application layer uses a Protocol for everything outside it.** Without one, a service would have to import infrastructure. Services have no Protocol. Each has one implementation, `dependencies.py` hands it to the controllers, and a test can replace it there.

| Port                                           | Owned by  | Adapter       |
| ---------------------------------------------- | --------- | ------------- |
| `DocumentParser`                               | ingestion | Docling       |
| `FactExtractor`                                | ingestion | Mistral Flash |
| `Embedder`                                     | knowledge | OpenRouter    |
| `ChunkIndex`                                   | knowledge | LanceDB       |
| `EventLog`                                     | runs      | Redis Streams |
| `OutboxRepo`                                   | outbox    | Postgres      |
| `JobQueue`                                     | outbox    | Dramatiq      |
| `FileStorage`                                  | files     | S3            |
| `Mailer`                                       | auth      | SMTP          |
| `AuthUnitOfWork`, `AuthRepo`                   | auth      | Postgres      |
| `ProjectUnitOfWork`, `ProjectRepo`, `ChatRepo` | projects  | Postgres      |

**Decision: one adapter per port.** We build no fallbacks and no in-memory versions. Unit tests mock the port, and integration tests use the real adapter.

**No port for these:**

- **Chat models.** LangChain's `BaseChatModel` already is that interface. Wrapping it again would hide useful features.
- **FastAPI.** It is already an outer layer that calls our code.
- **AG-UI events.** They are a published standard, so `agents`, `runs` and the `EventLog` port use the `ag_ui.core` types directly. An event format of our own would need a second translation and give nothing back.
- **LangGraph.** Graphs, checkpoints and resuming are already the right level of abstraction. LangChain agents, Deep Agents and our own graphs all become the same compiled graph, so that is the common interface. The cost: replacing LangGraph would mean rewriting `agents`. The other blocks would not change.

A port hides which _library_ we use, not every difference. Ingestion still has to know that a newly written chunk may not be visible immediately.

Read: [Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture) (the original article) · [Python Protocols](https://typing.python.org/en/latest/spec/protocol.html)

### Dependency injection

An object receives what it needs instead of creating it. This is how the right adapter reaches the code.

Each process has one place that chooses the concrete classes, called its **composition root**. In the web process it is `dependencies.py`, and FastAPI does the wiring:

```python
# dependencies.py
async def get_project_service(pool: PoolDep) -> ProjectService:
    return ProjectService(lambda: PostgresProjectUnitOfWork(pool))


ProjectServiceDep = Annotated[ProjectService, Depends(get_project_service)]
```

A route asks for `ProjectServiceDep` and does not know how the service is built. `PoolDep` has `scope="lifespan"`, so FastAPI opens one pool when the app starts and closes it when the app stops. Tests replace any of these functions through `app.dependency_overrides`.

The worker has no FastAPI, so it connects its classes in a plain function. Shortened:

```python
# cmd/worker.py
@asynccontextmanager
async def open_chat_job_executors() -> AsyncGenerator[ChatJobExecutors]:
    async with (
        AsyncConnectionPool(...) as pool,
        open_checkpointer(settings.database_url) as checkpointer,
        create_event_log_client(settings.redis_url) as event_log_client,
    ):
        yield ChatJobExecutors(
            run_executor=LangGraphRunExecutor(
                run_service=RunService(lambda: PostgresRunUnitOfWork(pool)),
                event_log=RedisEventLog(event_log_client),
                model=create_chat_model(api_key, model_settings.model_chat),
                checkpointer=checkpointer,
            ),
            chat_title_writer=ChatTitleWriter(
                project_service=ProjectService(lambda: PostgresProjectUnitOfWork(pool)),
                model=create_chat_model(api_key, model_settings.model_title),
            ),
        )
```

The services take plain constructor arguments and do not know about FastAPI, so both processes can use them.

| Option                          | You gain                         | You pay                                                        |
| ------------------------------- | -------------------------------- | -------------------------------------------------------------- |
| Global objects                  | Least typing                     | Hidden dependencies, awkward tests                             |
| **Plain constructor arguments** | Visible, checked by ty, no magic | Some wiring code, which FastAPI does for us in the web process |
| DI container library            | Less wiring in very large apps   | Another framework to learn; harder to trace                    |

**Lifetimes matter as much as wiring:**

| Lives for          | Objects                                                                  |
| ------------------ | ------------------------------------------------------------------------ |
| The process        | Settings, database pools, LanceDB connection, Redis client, checkpointer |
| One request or job | Database connection from the pool, current user                          |
| One agent run      | The graph, and later the project that its tools may read                 |

Open these connections _inside_ each worker process, so that they are not copied between processes. Open them on the event loop that runs the jobs, because async connections belong to one loop. Dramatiq's `AsyncIO` middleware starts that loop when the worker starts. The web process opens its pool when FastAPI starts for the same reason.

Read: [Dependency Injection](https://martinfowler.com/articles/injection.html) · [Composition Root](https://blog.ploeh.dk/2011/07/28/CompositionRoot/) · [DI in Python](https://www.cosmicpython.com/book/chapter_13_dependency_injection)

### Layers and transactions

| Part                                                  | Job                                                | Must not                       |
| ----------------------------------------------------- | -------------------------------------------------- | ------------------------------ |
| Controller (`transport/http/`)                        | Validate input, choose status codes, set cookies   | Contain rules or SQL           |
| Service (`application/*/service.py`)                  | Rules, order of steps, when to commit              | Contain SQL or know about HTTP |
| Unit of Work (`infrastructure/persistence/postgres/`) | One transaction and the repositories that share it | Contain rules                  |
| Repository (same file)                                | SQL in, typed objects out                          | Commit or make decisions       |

```python
async with self.unit_of_work() as uow:
    await uow.auth_repo.mark_login_code_used(login_id)
    await uow.auth_repo.add_session(user.id, token_hash, SESSION_LIFETIME)
    await uow.commit()
```

This follows [chapter 6 of Architecture Patterns with Python](https://www.cosmicpython.com/book/chapter_06_uow): nothing is saved without `commit()`. We differ in two ways. Services are shared between requests, so they create a new Unit of Work for each operation. Mocks test the order of steps, such as committing before sending an email. Locks, limits and constraints are always tested against real Postgres.

A Unit of Work covers only Postgres. Email, Redis and LanceDB cannot be rolled back, so they are used after the commit.

### Other patterns we use on purpose

| Pattern                                                                                                          | Where                                                         | Problem it solves                                          |
| ---------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- | ---------------------------------------------------------- |
| **Strategy**                                                                                                     | `GRAPH_BUILDERS`, a dictionary of functions that build graphs | Swap approaches and compare them with the same questions   |
| **Factory**                                                                                                      | `build_graph(run, model, checkpointer)`                       | Build objects with the right settings or scope             |
| **Pipeline**                                                                                                     | Ingestion                                                     | Small steps that can be tested and retried separately      |
| **State machine**                                                                                                | Run and document status                                       | Prevents impossible changes, such as `completed → running` |
| **Checkpoint**                                                                                                   | LangGraph, after each step                                    | A crashed run continues instead of starting again          |
| **[Transactional outbox](https://microservices.io/patterns/data/transactional-outbox.html)**                     | Every background job                                          | A change and its job are saved together or not at all      |
| **Lease**                                                                                                        | `runs.lease_expires_at`                                       | Another worker can take over a run whose worker died       |
| **Producer–consumer**                                                                                            | Web, queue, worker                                            | Slow work does not block a request                         |
| **Append-only log**                                                                                              | Redis Stream per run                                          | A reader can disconnect and catch up                       |
| **[Idempotent consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html)**        | Ingestion jobs                                                | Running a job twice gives the same result                  |
| **[Anti-corruption layer](https://learn.microsoft.com/en-us/azure/architecture/patterns/anti-corruption-layer)** | LangGraph chunks → AG-UI events                               | LangGraph changes stop at the edge                         |
| **[Orchestrator–workers](https://www.anthropic.com/research/building-effective-agents)**                         | Planned graph and Deep Agents workflows                       | Splits research whose steps are not known beforehand       |

### The transactional outbox

**The problem is called a dual write.** Starting a run changes Postgres _and_ adds a job to Redis. No transaction covers both. If the app crashes between them, the run is saved but never starts. In the opposite order, a job can start for a run that was never saved.

**Decision:** services never add jobs to Redis. They save a message in the `outbox_messages` table, in the same transaction as the change itself. A separate process, the _relay_, moves the messages to Redis.

```mermaid
sequenceDiagram
    participant W as Web process
    participant P as Postgres
    participant R as Relay
    participant Q as Redis queue
    participant K as Worker
    W->>P: one transaction: save run + outbox message
    P-->>R: NOTIFY, sent only on commit
    R->>P: claim the message for 30 seconds, commit
    R->>Q: add the job
    R->>P: delete the message, commit
    Q->>K: deliver the job
    K->>P: claim the run
```

```python
async with self.unit_of_work() as uow:
    await uow.run_repo.add_run(run_id, chat_id, workflow)
    await uow.outbox_repo.add_message(RunJob(run_id=run_id))
    await uow.commit()
```

| If this happens                                                  | Then                                         |
| ---------------------------------------------------------------- | -------------------------------------------- |
| The transaction rolls back                                       | There is no run and no message               |
| The relay is down                                                | Messages wait in Postgres                    |
| Redis is down                                                    | The claim runs out and the relay tries again |
| The relay dies after adding the job, before deleting the message | The job is added twice                       |

The last row is why the outbox promises **at least once**, never exactly once. So every job must be safe to run twice: a run is claimed first, and ingestion steps replace their own results.

**Rules**

- A message holds a job name and IDs, never content or secrets. The worker reads the current data from Postgres.
- The relay claims with `FOR UPDATE SKIP LOCKED`, so several relays can run side by side. It commits before it talks to Redis, so no transaction waits for the network.
- `NOTIFY` makes it fast. The relay also looks every five seconds, because a notification sent while it is disconnected is lost.
- Order is not guaranteed. No job may depend on another one having run first.
- Watch the age of the oldest message. If it grows, the relay or Redis is broken.

**The sweeper is still needed.** The outbox guarantees that a job reaches Redis, not that it is completed. A worker can die, and Redis can lose the last second of its data in a crash. The sweeper runs in the relay process. It looks for runs and documents that are not progressing, and writes a new outbox message for them.

We write this ourselves, in one table and one small loop. The alternative is Procrastinate, a queue inside Postgres that would need no relay. We keep Dramatiq, and learn the pattern that also works with any other queue.

**Every place where two stores can disagree:**

| Change                   | Second store | How we keep them together                                                                                                                               |
| ------------------------ | ------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Start a run or ingestion | Redis queue  | Outbox                                                                                                                                                  |
| Delete a document        | LanceDB, S3  | Remember its ID in `document_deletions` in the same transaction. The sweeper deletes its files and chunks later                                         |
| Upload a file            | S3           | The row first, as `uploading`. It becomes `queued` once the API has seen the file. The sweeper deletes rows that wait longer than a day                 |
| Save chunks              | LanceDB      | One write replaces all chunks of the document, so it can be repeated. The status changes last                                                           |
| Finish a run             | Redis Stream | Postgres first. The API sends the final event if it is missing                                                                                          |
| Send a login code        | Email        | Sent directly after the commit. The outbox would have to store the code in plain text. If sending fails, the user sees an error and asks for a new code |

### Patterns we leave out

| Pattern                                        | Why not now                                                                           |
| ---------------------------------------------- | ------------------------------------------------------------------------------------- |
| Fake repositories and other in-memory adapters | They cannot test locks or constraints, and may behave differently from the real thing |
| CQRS and event sourcing                        | They solve scale and audit problems we do not have                                    |
| Generic `BaseRepository`                       | Each block needs different queries                                                    |

**Check yourself:** suppose Docling has to be replaced one day. Which files change, and which must not?

Further reading: [Architecture Patterns with Python](https://www.cosmicpython.com/book/preface), a free online book. It uses more patterns than we do, so read it for the reasoning, not as a checklist.

### What we test, and where

How to decide what is worth testing is in [the guide to writing tests](tests.md).

| Kind                                          | Uses                                                                                                                        | Covers                                                                                                  | Runs                                                          |
| --------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| **Unit** (`backend/tests/unit`)               | Our code only; ports are mocked, chat models are LangChain's fake ones, and graphs run with LangGraph's own `InMemorySaver` | Rules, order of steps, status codes, plan validation, the LangGraph → AG-UI mapper                      | Every pull request                                            |
| **Client** (`client/tests`)                   | Vitest, Testing Library and jsdom; only `fetch` is stubbed                                                                  | Client decisions, forms and navigation; recorded AG-UI streams through the real `@ag-ui/client`         | Every pull request                                            |
| **Integration** (`backend/tests/integration`) | Real Postgres, Redis, SeaweedFS, LanceDB, Mailpit and Docling                                                               | SQL, locks, constraints, parsing a real document, reconnecting, recovery after a killed worker or relay | On your machine before merging, and after each push to `main` |
| **Evaluation**                                | Real models through OpenRouter                                                                                              | Answer quality on questions with known answers                                                          | By hand, because it costs money and results vary              |

- Integration tests may be slow. That is why pull requests do not wait for them.
- Integration tests never call OpenRouter. They use fixed vectors and fake chat models, so they are free and repeatable.
- For Docling, we test _our_ part: that sections, pages and positions from one small document end up in the right chunks. We do not test how well Docling reads PDFs in general; the evaluation shows that.
- The price of this split: a broken query or lock can reach `main` if nobody ran the integration tests before merging.

---

## Block 1: Foundation

**Job:** project setup, settings, code checks and local services.

**Decisions**

- One uv project. [Workspaces](https://docs.astral.sh/uv/concepts/projects/workspaces/) are useful when packages need separate dependencies or releases; ours do not.
- Ruff for formatting and linting, ty for types. ty is younger than mypy and Pyright, so expect some gaps with dynamic libraries.
- Postgres and Redis run in Docker Compose. The API and the worker run directly, which keeps debugging easy.
- Settings load from environment variables into one typed object. The app refuses to start when one is missing.

**Read:** [uv projects](https://docs.astral.sh/uv/guides/projects/) · [Ruff configuration](https://docs.astral.sh/ruff/configuration/) · [ty configuration](https://docs.astral.sh/ty/configuration/) · [Pydantic Settings](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/)

**Check yourself:** what does `uv.lock` guarantee that `pyproject.toml` does not?

## Block 2: Authentication

**Job:** turn a request into a `user_id`. _Authentication_ asks who you are; _authorization_ asks whether you may open this project. The second check belongs in `projects`, on every query.

| Option             | You gain                               | You pay                                                          |
| ------------------ | -------------------------------------- | ---------------------------------------------------------------- |
| **Session cookie** | Simple, easy to revoke, works with SSE | Needs CSRF protection                                            |
| JWT in a header    | Suits mobile apps and third-party APIs | Hard to revoke; browser `EventSource` cannot send custom headers |
| External provider  | No password handling                   | Another service and OAuth to learn first                         |

**Decision:** log in with a six-digit code sent by email, then use our own sessions in Postgres. There are no passwords to store or reset, and the first login creates the account. The cost is that login depends on email, and anyone who can read the inbox can log in.

```text
POST /auth/codes    {email}           → 202 {login_id}, code sent by email
POST /auth/session  {login_id, code}  → 201 + session cookie
GET  /auth/session                    → current user, or 401
DELETE /auth/session                  → 204, session deleted
```

| Rule                                                               | Attack it limits                                                                          |
| ------------------------------------------------------------------ | ----------------------------------------------------------------------------------------- |
| A code lasts 10 minutes, works once and allows 5 attempts          | Guessing                                                                                  |
| 5 codes per email address per hour                                 | Guessing across many codes; flooding an inbox                                             |
| Codes and session tokens are stored only as hashes                 | A leaked database                                                                         |
| Cookie is `HttpOnly`, `SameSite=Lax`, `Secure` and named `__Host-` | Script theft, cross-site requests, network snooping, cookies planted by another subdomain |
| Changes are refused unless `Origin` is exactly our app             | Cross-site request forgery                                                                |

We do not use Starlette's `SessionMiddleware`. It keeps the session in a signed cookie, while a row per session lets us end one device's session immediately.

**Domains:** the client and API use separate addresses, locally and in production. Local development uses plain HTTP, so nobody has to install a certificate.

|        | Local                   | Production example        |
| ------ | ----------------------- | ------------------------- |
| Client | `http://localhost:5173` | `https://app.service.com` |
| API    | `http://localhost:8000` | `https://api.service.com` |

These are different _origins_, so the API needs CORS, but the same _site_, so the login cookie still works. One origin would avoid CORS; separate ones let us host each side independently.

Plain HTTP is accepted only for `localhost`, and there the cookie is not `Secure`, because Safari would refuse it. Test HTTPS and cookies across subdomains before the first deployment: local development does not cover them.

**Before opening this to the public:** add a limit per IP address, plus encryption and a login for the production mail server.

**Email:** in development, Mailpit catches every message and delivers nothing. Tests log in with made-up addresses and read the code through Mailpit's API.

**Read:** [FastAPI dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/) · [OWASP sessions](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) · [Mailpit](https://mailpit.axllent.org/docs/)

**Check yourself:** user A is logged in and guesses the ID of user B's project. Which line of code stops them?

## Block 3: API layer

**Job:** validate input, call another block, format the output. No business logic.

```text
POST   /projects                    {name} → 201 {project}
GET    /projects                    200 {projects}
GET    /projects/<id>               200 {project}
PATCH  /projects/<id>               {name} → 200 {project}
DELETE /projects/<id>               204, or 409 while it contains documents
POST   /projects/<id>/chats         {run_id, question} → 201 {chat}, whose run is followed with GET /runs/<id>/events
GET    /projects/<id>/chats         200 {chats}
GET    /chats/<id>                  200 {chat}
PATCH  /chats/<id>                  {title} → 200 {chat}
DELETE /chats/<id>                  204
GET    /projects/<id>/documents     200 {documents}, with ingestion status
POST   /projects/<id>/documents     {file_name, size_bytes, sha256} → 200 {document, upload}, where to send the file
POST   /documents/<id>/complete     202 {document}, once the file has been sent
GET    /documents/<id>/file         200 {url}, where to download the PDF for 5 minutes
DELETE /documents/<id>              204
GET    /chunks/<id>                 200 {chunk}, the text behind a citation and its place on the pages
GET    /chats/<id>/runs             200 {runs}, each with its status and messages
POST   /chats/<id>/runs             AG-UI: ask a question → 200 + SSE stream
GET    /runs/<id>/events            ours: the same stream again, from its first event, also after the run
POST   /runs/<id>/cancel            ours: 202, cancel a run
```

Projects, chats and documents are listed newest first, runs and their messages oldest first. There is no pagination yet; each list is wrapped in an object so that a cursor can be added.

Still to come:

```text
POST /chats/<id>/runs               also answer an interrupt, or continue an earlier run
```

`202 Accepted` means "I have taken the job, but it is not finished."

`POST /chats/<id>/runs` is an exception. AG-UI's [HTTP binding](https://docs.ag-ui.com/spec/1.0/basic/transports/http-sse.md) requires that the POST itself returns the event stream. The route still does no research: it saves the run with its outbox message, and then only forwards events from Redis.

**What we accept from the browser.** The body is AG-UI's `RunAgentInput`. AG-UI treats its `messages` as the complete history, but a browser can change them, so we deliberately trust less:

| Field                       | What the server does                                                                                                             |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| `threadId`                  | Must equal the chat ID in the path, and the chat must belong to the user                                                         |
| `runId`                     | A UUID made by the client, stored as the run ID. The same ID again joins the existing run; an ID used in another chat is refused |
| `messages`                  | Uses only the last one, and only if it is a new text message from the user. History comes from Postgres                          |
| `resume`                    | Ignored until there are interrupts. Then: answers to those of the chat's latest run                                              |
| `forwardedProps`            | Only `serch.workflow`, which is checked. Later also `serch.continueRunId`                                                        |
| `tools`, `state`, `context` | Ignored                                                                                                                          |

**Errors** follow [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) and use the content type `application/problem+json`:

```json
{
  "type": "/problems/invalid-code",
  "title": "The login code is not valid",
  "status": 401,
  "detail": "The code is wrong, has expired or was already used. Request a new one."
}
```

Clients decide what to do from `type`, never from the text. Ordinary HTTP errors, such as 404, use `about:blank`. Validation errors add an `errors` list with a JSON Pointer to each invalid field.

Problem details work only until the stream starts. After that the status is already `200`, so failures arrive as a `RUN_ERROR` event. Its `code` is as stable as a problem `type`.

**Decision: FastAPI, with async code from the route down to the database driver.**

| Option                              | You gain                                                                | You pay                                                                               |
| ----------------------------------- | ----------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| Blocking code, a thread per request | Simple code, and every library works                                    | Each open answer stream holds a thread                                                |
| Async routes, blocking services     | Services stay simple                                                    | Service calls share FastAPI's 40 threads, and the code has two styles                 |
| **Async everywhere**                | An idle stream costs almost nothing, and web and worker share one style | One blocking call stalls every request, and a forgotten `await` silently does nothing |

Short database queries do not get faster. The reason is the answer streams, which stay open for minutes and mostly wait. Three checks limit the price: Ruff's `ASYNC` rules find blocking calls, ty finds a forgotten `await`, and the tests fail on warnings.

- A stream must not hold a database connection while it waits; the pool has only 10 by default (`APP_DATABASE_POOL_SIZE`).
- Cancelling a request rolls its transaction back and returns the connection.
- `fastapi dev` runs the app with reloading, for development only. It finds the app through `[tool.fastapi]` in `pyproject.toml`.
- In production, use `uvicorn serch.cmd.server:app --timeout-graceful-shutdown 5`. Without that limit, the server waits for every open answer stream before it stops, and `fastapi run` has no such option. Browsers connect again by themselves.
- The API reference at `/docs` and the `/openapi.json` file behind it are off unless `IS_API_REFERENCE_ENABLED` is true, because anyone could read them. `.env.example` turns them on for development. [Scalar](https://scalar.com/products/api-references/integrations/fastapi) draws the page; Swagger UI and ReDoc stay off. The reference does not show the shape of responses, because our routes do not declare it yet.

**Read:** [Concurrency and async](https://fastapi.tiangolo.com/async/) · [Lifespan](https://fastapi.tiangolo.com/advanced/lifespan/) · [Bigger applications](https://fastapi.tiangolo.com/tutorial/bigger-applications/) · [Async connection pools](https://www.psycopg.org/psycopg3/docs/advanced/pool.html)

**Check yourself:** `POST /chats/<id>/runs` stays open until the answer is complete. Why is that different from doing the work inside the request?

## Block 4: Projects and chats

**Job:** own the ordinary application data and the authorization checks.

**Decisions**

- Postgres rather than SQLite, because the web and worker processes both write.
- Raw SQL through psycopg 3, not an ORM. We learn Postgres itself, see every query, and keep graph queries natural. In return, ty cannot catch a misspelled column, so every query gets a test against a real Postgres database.
- Migrations are plain SQL files run by dbmate. `db/schema.sql` always shows the full current structure.
- Values are always passed as query parameters, never pasted into the SQL text.
- Store chat messages in our own table _and_ agent state in LangGraph checkpoints. This duplicates some text. In return, the UI does not depend on LangGraph's internal format, and checkpoints can be deleted.
- `messages` holds what the user asked and the final answers with their citations. A new run reads its history from here, never from an earlier run's checkpoints.
- The API returns messages inside their run, in AG-UI's message format, so stored and live messages look the same to the client. AG-UI messages have no timestamp, so the API returns none. Citations are in `metadata["serch.citations"]`, which is left out when there are none.
- Every query checks the owner through `projects.user_id`. Another user's ID and an unknown ID give the same 404, so nobody can find out which IDs exist.
- Creating a chat locks its project with `FOR KEY SHARE`. If the project is being deleted at that moment, the user gets a 404 instead of a foreign key error.
- A project that contains documents cannot be deleted yet (409), because their files and chunks must be deleted too. `document_deletions` makes this possible, but it is not built yet.

**Read:** [psycopg basics](https://www.psycopg.org/psycopg3/docs/basic/usage.html) · [Query parameters](https://www.psycopg.org/psycopg3/docs/basic/params.html) · [Row factories](https://www.psycopg.org/psycopg3/docs/advanced/rows.html) · [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)

**Check yourself:** what would break if the UI read its messages directly from checkpoints?

## Block 5: LLM gateway

**Job:** provide models by _role_, so no other block names a provider.

```bash
OPENROUTER_API_KEY=...                       # .env only, never committed
MODEL_CHAT=mistralai/mistral-5-flash
MODEL_TITLE=mistralai/ministral-3b-2512
MODEL_EXTRACTION=mistralai/mistral-5-flash
MODEL_EMBEDDING=mistralai/mistral-embed-2312
```

OpenRouter listed this on 2026-12-22, and the model for titles on 2026-12-29:

| Model                          | Role                           | Context   | Price per million tokens |
| ------------------------------ | ------------------------------ | --------- | ------------------------ |
| `mistralai/mistral-5-flash`    | Chat, extraction               | 1,048,576 | $0.084 in / $0.24 out    |
| `mistralai/ministral-3b-2512`  | Titles of chats                | 131,072   | $0.10 in / $0.10 out     |
| `mistralai/mistral-embed-2312` | Embeddings, 1,024 numbers each | 8,192     | $0.10 in                 |

Mistral 5 Flash is listed with both tool calling and structured output, which agents and extraction need.

Ministral 3B writes a title in about half a second. Mistral 5 Nano costs less per token, but it always reasons first, so it is slower and pays for tokens that nobody reads.

**Why separate roles for extraction and embeddings?** "Feature extraction" can mean two things:

- **Extracting entities and facts** produces JSON. Mistral Flash does this.
- **Creating embeddings** produces vectors for search. This needs an embedding model; Flash is a chat model.

**Decision: Mistral for every role.** One vendor handles the chats and the text of the documents, so there is one set of terms and privacy rules. We give up price and choice for embeddings: `baai/bge-m3` and `qwen/qwen3-embedding-8b` cost a tenth, and the Mistral model is from 2023. If the test questions show that search misses the right chunks, compare it with those two.

**Trade-offs**

- OpenRouter gives us one key and easy comparisons. It also adds a network hop, and providers behind the same model can behave differently.
- `require_parameters` sends requests only to providers that support the features we use.
- `data_collection: "deny"` excludes providers that store prompts, because documents can be private.

**`ChatOpenRouter` needs stricter settings than its defaults.** We tested it against a server that fails on purpose:

| By default                                                                     | What we do                                                                    |
| ------------------------------------------------------------------------------ | ----------------------------------------------------------------------------- |
| An answer that is cut off counts as complete                                   | `require_finish_signal=True` raises an error                                  |
| So does an answer during which the provider fails                              | `OpenRouterChatModel` raises an error                                         |
| `max_retries=0` makes the OpenRouter SDK retry server errors for up to an hour | `model_kwargs={"retries": None}` switches that off. The graph retries instead |
| Requests carry the name and address of LangChain                               | `app_title` and `app_url` are empty                                           |

- Changing the chat model is a settings change. Changing the embedding model means re-embedding every document, because vectors from different models are not comparable.

**Embeddings use OpenRouter's own SDK,** because `langchain-openrouter` has no embeddings. We send 32 chunks per request, which is about 16,000 tokens. A failed request is repeated for 20 seconds. After that, or without credit, the document waits and is tried again five minutes later. One paper of 27 pages costs about $0.003.

**Read:** [ChatOpenRouter](https://docs.langchain.com/oss/python/integrations/chat/openrouter) · [OpenRouter embeddings](https://openrouter.ai/docs/api_reference/embeddings) · [Provider selection](https://openrouter.ai/docs/guides/routing/provider-selection) · [Structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs)

**Check yourself:** why can we switch chat models in the middle of a chat but not embedding models?

## Block 6: Document ingestion

**Job:** turn a file into searchable, connected knowledge.

```mermaid
flowchart LR
    upload --> parse --> chunk --> embed --> searchable(["SEARCHABLE"])
    searchable --> extract["extract facts"] --> resolve["resolve entities"] --> complete(["COMPLETE"])
```

**Decision: a fixed pipeline, not an agent.** We already know the steps, so an agent would add cost and unpredictability. Use agents where the next step depends on what was just found.

| Choice     | Start with                                            | Alternative           | Why                                                                                                                                                     |
| ---------- | ----------------------------------------------------- | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| PDF parser | Docling                                               | PyMuPDF, not built    | Docling understands sections, tables and formulas, and its code is MIT licensed. PyMuPDF is much lighter and faster, but AGPL or commercially licensed. |
| Chunking   | By section, then size, with Docling's `HybridChunker` | Fixed size            | Research papers have useful structure                                                                                                                   |
| Extraction | One call per section                                  | One call per document | Smaller calls are easier to retry and trace to evidence                                                                                                 |

**Decision: files are in S3, not on a disk.** The API and the ingestion worker can then run on different machines. We give up the simplicity of a folder and need one more service.

- **SeaweedFS** stands in for S3 on your machine and in the integration tests, because MinIO is archived. It does not copy the permissions, delays and exact errors of AWS.
- **AWS SDK for Python v4** is the client, because it is async without a community wrapper. It is a [developer preview](https://docs.aws.amazon.com/sdk-for-python/v4/guide/choosing-sdk.html) that AWS does not support in production, so its exact version is pinned. It cannot sign links yet, so AWS's older `botocore` does only that. This needs no network.
- The backend reads files as a whole, so an upload may have at most 50 MB.
- What Docling read is stored next to the original. Chunks and embeddings can then be made again without parsing again.

**Decision: the browser sends files straight to S3.** The API never holds a file in memory and stays free for other requests. We give up a single request for an upload, and must clean up uploads that are never finished.

1. The browser describes the file: its name, size and SHA-256 hash. The API saves the document as `uploading` and returns a signed link that is valid for 15 minutes.
2. The browser sends the file to the link. The size and hash are part of the signature, so S3 refuses any other file.
3. The browser says that it is done. The API does not trust this: it reads the size and the first bytes from S3. Then it makes the document `queued`, or deletes it if the file is not a PDF.

- **After a failure the browser starts again.** The same file in the same project leads to the same document. There are no resumable uploads such as tus, because S3 does not support them and papers are small.
- **A deleted document keeps its file for 75 minutes.** Its link could still be used until then, and an upload under way would bring the file back.
- **The bucket must accept requests from our page.** Compose sets this for SeaweedFS. A bucket at AWS needs a CORS rule for `GET`, and for `PUT` with the header `x-amz-checksum-sha256`.

**What Docling costs**

- About 1 GB installed, plus 500 MB of models that it downloads on first use. We tried one paper of 27 pages on a Mac. It took 30 seconds and up to 4 GB of memory.
- Parsing keeps the CPU busy, while agent runs mostly wait for the LLM. So ingestion gets its own Dramatiq queue and worker process. Otherwise a large document could slow down runs, or stop them from renewing their leases.

**Decision: Docling runs in a process of its own,** a child of the worker. A thread cannot be stopped, but this process can be killed when a document takes longer than 15 minutes, is deleted or has to be handed over. If it crashes, the worker survives and starts a new one. We give up some simplicity, and the file and its result are copied between the processes.

**What we clean up**

- Labels inside figures are dropped, but captions stay. In our paper they were 48,000 pieces of text.
- Some drawing programs hide the source code of formulas in a figure, as text that nobody can see. We drop text that is packed far too densely for its area.
- Docling finds headings but not their levels. We take them from the numbers, so 2.1 belongs to 2. Headings without numbers stand alone.
- Chunks of the bibliography are marked, so that search can leave them out.

**What stays imperfect:** formulas are plain characters and not LaTeX, a complicated table header can be read wrongly, and scanned pages without text are refused because OCR is off.

**How a document moves on**

1. The worker claims a `queued` document. It becomes `processing` with a lease of one minute, which the worker renews every ten seconds.
2. It saves the cleaned text as `parsed.json` and the chunks as `chunks.json`, next to the original.
3. It embeds the chunks, stores them in LanceDB and marks the document as `searchable`. If this fails, the next worker starts from `chunks.json` and does not parse again.
4. If the worker dies, the sweeper queues the document again. It becomes `failed` after three attempts. A file that cannot be read fails at once, with an `error_code` that the client explains.
5. If S3 or OpenRouter is down, the document goes back to `queued`, and the sweeper adds a new job after five minutes.

Each chunk stores its pages and positions as fractions of the page size, so that a citation can point to the exact place in the document.

Each step must be **safe to run twice**, because jobs can be retried. A chunk is identified by its document and position, and saving replaces all chunks of the document at once, so a retry leaves no duplicates and no old chunks.

**Read:** [Docling](https://docling-project.github.io/docling/) · [Docling chunking](https://docling-project.github.io/docling/concepts/chunking/) · [Structured output in LangChain](https://docs.langchain.com/oss/python/langchain/structured-output)

**Check yourself:** the worker crashes after saving chunks but before marking the job complete. What happens on retry?

## Block 7: Knowledge

**Job:** store and search both graphs. It offers a few plain functions, such as `search_chunks`, `read_document`, `find_entity` and `facts_about`.

### Lexical graph, in LanceDB

What the documents _say_: document → section → chunk.

**Decision: LanceDB is in S3, next to the files.** Every process can then use it without a shared disk. We tried four processes that wrote to one table in SeaweedFS at the same time, and no row was lost or doubled. We give up some speed compared to a local disk.

- One table per embedding model holds the chunks of all projects. We give up physical separation between projects, but get simpler maintenance.
- **Postgres decides what can be searched.** A search first asks Postgres for the finished documents of the project, then looks only at their chunks. A deleted or half-saved document is never found, even while its chunks still exist.
- Hybrid search: vectors find similar _meaning_, while full-text search finds exact terms such as `BERT-large`. Both rankings are joined with reciprocal rank fusion, so a chunk that ranks high in both comes first.
- The headings are searched together with the text, because they often name what the text only refers to. Bibliographies are left out, because they match many questions without answering them.
- `read_consistency_interval` is zero, so every process sees new chunks at once.
- `optimize()` runs after every document. With 20,000 chunks a search took 370 ms before it and 32 ms after it, on a Mac with SeaweedFS.
- There is no vector index. The search compares the query with every chunk of the project, which is exact and fast enough at this size.
- The full-text search knows the endings and stop words of English. Text in other languages is found by its meaning and by exactly the same words.
- **Deleted text is not gone at once.** Its chunks are deleted after 75 minutes, but LanceDB keeps them in its files until a later `optimize()` rewrites them.
- After a change of the embedding model, every document must be embedded again and the old table deleted. There is no command for this yet.

### Subject graph, in Postgres

What the model _thinks_ the documents mean: entities, facts and evidence.

| Option              | You gain                                 | You pay                                         |
| ------------------- | ---------------------------------------- | ----------------------------------------------- |
| **Postgres tables** | One database, transactions, familiar SQL | Long graph paths are awkward                    |
| Neo4j               | Natural graph queries                    | Another database and query language             |
| LanceDB tables      | Nothing new to run                       | Weak fit for relationships and frequent updates |

Entity merges ("GPT-4" and "GPT 4") are stored as suggestions that can be undone.

**Read:** [LanceDB consistency](https://docs.lancedb.com/oss/v0-42-1/tables/consistency.md) · [LanceDB guarantees](https://docs.lancedb.com/oss/v0-42-1/basics/guarantees.md) · [Filtering](https://docs.lancedb.com/oss/v0-42-1/search/filtering.md) · [Hybrid search](https://docs.lancedb.com/search/hybrid-search) (Enterprise page, useful for the concept) · [GraphRAG paper](https://arxiv.org/abs/2404.16130)

**Check yourself:** give one question that chunk search answers well, and one that needs the subject graph.

## Block 8: Agents

**Job:** answer research questions using the knowledge tools.

**State:** `single` and `research` are built, with tools for documents and dates. [The overview](overview.md#the-agents) explains them. The agents in this table and the other workflows are still a plan.

| Agent               | Tools                        | Returns                         |
| ------------------- | ---------------------------- | ------------------------------- |
| Coordinator         | Delegation, planning         | Final answer with citations     |
| Document researcher | The document tools           | Findings and chunk IDs          |
| Graph analyst       | `find_entity`, `facts_about` | Connections and contradictions  |
| Citation checker    | `read_document`              | Supported or unsupported claims |

**How the libraries relate:** LangChain supplies models, tools and a basic agent. LangGraph adds state, checkpoints and streaming. Deep Agents builds on both with planning, files and subagents. Every workflow, including Deep Agents, therefore runs on LangGraph and is resumed in the same way.

**Trade-off:** researchers keep their reading out of the coordinator's context and can work in parallel. They also use more tokens, and details can be lost in their summaries. So first build _one_ agent with search tools and use it as the baseline. Researchers stay only if they give better answers.

**Risks**

- A small model may delegate badly. Model roles let us try a stronger coordinator while researchers stay on Flash.
- Documents are untrusted input and may contain instructions aimed at the model. Our agents get read-only knowledge tools and no shell.
- Runs need limits on steps, time and cost. LangGraph's own step limit is very high by default (10,007) and starts again after each resume. LangChain's middleware counts model and tool calls in the checkpoints instead, so its limits also hold after a crash. Tokens and cost are not limited yet.
- Deep Agents adds file tools and a general-purpose subagent by default. The files live in checkpoints, not on disk. Limit the tools for the coordinator _and_ every subagent, and never use its shell or filesystem backends.
- Deep Agents is not yet at 1.0. Pin exact versions of it and of LangGraph.

**Read:** [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview) · [Subagents](https://docs.langchain.com/oss/python/deepagents/subagents) · [Backends](https://docs.langchain.com/oss/python/deepagents/backends) · [OWASP prompt injection](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)

### Swappable workflows

The workflow is what this project studies, so it is a replaceable part. It is the _whole team_, from question to final answer, not one agent.

**Decision: a workflow is a LangGraph graph, with no Protocol of our own around it.** Each one is a function that builds a compiled graph, and choosing one is a dictionary lookup in `agents/workflows.py`:

```python
GRAPH_BUILDERS = {
    SINGLE: build_single_graph,
    RESEARCH: build_research_graph,
}
```

`agents/executor.py` treats them all alike. Shortened:

```python
graph = build_graph(run, model, checkpointer)
config = {"configurable": {"thread_id": str(run.graph_thread_id)}}

stream = graph.astream(
    graph_input,
    config,
    stream_mode="messages",
    subgraphs=True,
    version="v2",
    durability="sync",
)

async for part in stream:
    await event_writer.write(mapper.map_part(part))
```

- **One rule makes this work:** every graph takes `messages` (the history and the new question) and ends with the answer as its last message. Anything else in its state is private to that graph.
- Tools that need the project are created for one run and know its project. It is never an argument that the model chooses. We tried LangChain's runtime `context` for this, but it must be a dataclass, and LangChain copies it with everything inside on every tool call.
- `AgUiMapper` is the only place that knows both LangGraph's output and AG-UI. It covers what happens _inside_ a run. The executor adds the start and the end.
- After the stream, the state of the graph holds the final answer. With interrupts, it will also tell which are open.
- Citations are chunk IDs in the answer. Our code keeps only those that a tool has shown to an agent of this run, or that an earlier answer in the chat cites.

**Decision: agents cite with short IDs in the text.** A chunk has the ID `<document ID>-<position>`. Agents see and write only its end, such as `[a1b2c3d4-12]`, because it costs few tokens and even a small model copies it correctly.

- Each tool result lists its chunks in `metadata["serch.readChunks"]`. The events of a run survive a crash, so the next worker still knows what the agents have read.
- Researchers cite in the same way, and the coordinator copies their citations into the answer.
- The stored answer keeps the text as the model wrote it. The client turns the citations into numbers and hides IDs that are not among them.
- This proves that an agent has read the chunk. It does not prove that the chunk supports the sentence, which is the work of the citation checker.

Example: _"Tell me about A and B. How do they connect with C?"_

`single`: one agent does everything.

```mermaid
flowchart LR
    question([question]) --> agent["one agent"] --> answer([answer])
```

`parallel`: independent researchers, then one synthesis.

```mermaid
flowchart LR
    question([question]) --> split
    split --> a["research A"] & b["research B"] & abc["research A, B and C"]
    a & b & abc --> synthesize --> answer([answer])
```

`planned`: tasks can wait for each other.

```mermaid
flowchart LR
    question([question]) --> plan
    plan --> a["research A"] & b["research B"]
    a & b --> connect["connect with C"] --> synthesize --> answer([answer])
```

`deep`: the coordinator decides as it goes.

```mermaid
flowchart LR
    question([question]) --> coordinator
    coordinator <--> subagents["any subagents it chooses"]
    coordinator --> answer([answer])
```

`research`: like `deep`, but the coordinator can only start researchers, and they cannot start others.

| Workflow   | Who decides the graph?                        | Strength                                     | Weakness                                  |
| ---------- | --------------------------------------------- | -------------------------------------------- | ----------------------------------------- |
| `single`   | Nobody; there is one agent                    | Cheap baseline                               | One context holds everything              |
| `research` | The model, one round of researchers at a time | Little code; adapts to the question          | A small model may split badly             |
| `parallel` | Our code; the model only splits the question  | Fast, predictable                            | Branches cannot use each other's findings |
| `planned`  | The model, once, as data we can check         | Handles dependencies; the graph can be saved | A bad plan harms the whole run            |
| `deep`     | The model, continuously                       | Adapts to what it finds                      | Hard to reproduce; cost varies            |

`single` and `research` use LangChain's `create_agent` and `deep` uses Deep Agents; all return a LangGraph graph. We write the graphs of `parallel` and `planned` ourselves. LangGraph's `Send` starts a variable number of parallel workers.

For `planned`, the model produces a plan that our code validates (no cycles, no unknown IDs, a maximum number of tasks) and runs:

```python
class PlannedTask(BaseModel):
    id: str
    question: str
    depends_on: list[str] = []
```

**Shared by all workflows:** the knowledge tools, a `Finding` format (claim, chunk IDs, confidence), and limits on steps and cost. The multi-agent workflows also share the researcher and synthesizer prompts where possible. Then a comparison measures the graph rather than different prompts.

**Saved with every run:** workflow name and version, and when it started and ended. To compare workflows, also save the models, tokens and cost.

### Checkpoints: how a run survives a crash

LangGraph saves the state of a graph in Postgres after each step. A series of these checkpoints is a _thread_ in LangGraph and a _graph thread_ here. Running the same graph thread again with no new input continues it.

| Situation                                         | Input to the graph            | What runs again                                                       |
| ------------------------------------------------- | ----------------------------- | --------------------------------------------------------------------- |
| No checkpoint yet                                 | Question and history as input | Everything                                                            |
| Worker died, node failed, or run was cancelled    | `None` as input               | Only nodes that had not finished; finished parallel branches are kept |
| Graph asked the user something with `interrupt()` | `Command(resume=answers)`     | The node that asked, from its first line                              |

The worker does not need to know why a run was delivered. The checkpoints tell it: if there is one, the input is `None`, otherwise the history and the question. `Command(resume=answers)` comes with the first interrupt.

With `None`, a finished graph runs nothing and an interrupted one asks again. So delivering the same job twice is safe here too.

**The unit of resuming is the node.** An unfinished node starts again, including its LLM calls. So keep nodes small, with one LLM call each, or wrap each call in LangGraph's `@task`, whose finished results are kept. Whatever a node writes elsewhere must be safe to write twice.

**Decision: one thread per question, not per chat.** The thread ID is the ID of the run that asked the question. We call it `graph_thread_id`, because AG-UI uses "thread" for the chat.

|                                 | One thread per chat                   | **One thread per question**       |
| ------------------------------- | ------------------------------------- | --------------------------------- |
| Memory between questions        | Automatic                             | We load it from `messages`        |
| Changing workflow within a chat | Different state formats mix           | Isolated                          |
| New question after a crash      | Silently discards the unfinished work | Both survive                      |
| Cleaning up                     | All or nothing                        | Delete one question's checkpoints |

**Settings**

- `durability="sync"`: each step is saved before the next one starts. `exit` would save nothing in a crash. The extra writes are tiny beside an LLM call.
- `AsyncPostgresSaver`, with its own connection pool and `search_path=langgraph`.
- dbmate owns the checkpoint tables, like all others. We copy the package's SQL into a migration and never call `setup()` in the app. An integration test compares our tables with the ones `setup()` creates, so an upgrade cannot change them unnoticed.
- List our own state types in the serializer's allowlist. An unlisted type comes back as a plain dictionary, without an error.
- Do not put a `run_id` in the graph's config. If it matches the last checkpoint, LangGraph ignores new input.
- Checkpoints contain text from documents, and LangGraph's encryption covers only part of them. Protect them like the documents themselves.
- Delete a graph thread seven days after its last run ended. An open interrupt expires with it.

**Changing a graph** also affects runs that are already under way. Adding a node or an optional state field is safe. After removing or renaming one, LangGraph can finish without an error _and_ without an answer. So raise the workflow version for such changes, refuse to continue a run with another version, and treat a missing answer as a failure.

**Read:** [LangGraph workflows](https://docs.langchain.com/oss/python/langgraph/workflows-agents), especially parallelization and orchestrator-worker · [Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers) · [Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance) · [Backward compatibility](https://docs.langchain.com/oss/python/langgraph/backward-compatibility)

**Check yourself:** when is one agent with good tools better than four agents? In the example, should the connection task wait for A and B?

## Block 9: Runs and streaming

**Job:** run a question in the background, show its progress live, and survive crashes and lost connections.

LangGraph and AG-UI solve different halves of this, and neither covers the other:

| If this breaks             | This repairs it       | Its limit                                             |
| -------------------------- | --------------------- | ----------------------------------------------------- |
| The worker                 | LangGraph checkpoints | Knows nothing about browsers or who may work on a run |
| The browser's connection   | Our Redis event log   | AG-UI defines the events, but no way to reconnect     |
| Knowing which run is alive | The `runs` table      | –                                                     |

### Three IDs

| Name              | In AG-UI   | In LangGraph | Lives for                           |
| ----------------- | ---------- | ------------ | ----------------------------------- |
| Chat ID           | `threadId` | –            | The whole chat                      |
| Run ID            | `runId`    | –            | One stream, from start to end       |
| `graph_thread_id` | –          | `thread_id`  | One question, over one or more runs |

The last two differ because AG-UI closes a run when it asks the user something. The answer arrives as a _new_ run, which must continue the _old_ checkpoints:

```mermaid
flowchart LR
    subgraph one["Graph thread 1"]
        run1["Run 1: Compare A and B"] -->|"interrupted: Is this plan right?"| run2["Run 2: Yes"]
        run2 --> done2(["completed"])
    end
    subgraph three["Graph thread 3"]
        run3["Run 3: What about C?"] --> done3(["completed"])
    end
    one -->|next question| three
```

### Status of a run

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: worker claims it
    running --> queued: worker died or handed it over
    queued --> cancelled: user cancels
    running --> completed
    running --> interrupted: waits for the user
    running --> cancelled: user cancels
    running --> failed
    completed --> [*]
    interrupted --> [*]
    cancelled --> [*]
    failed --> [*]
```

A run is `running` only while a worker holds its lease. If the worker dies, the run becomes `queued` again when the sweeper notices it, after about 35 seconds at most. `completed`, `interrupted`, `cancelled` and `failed` never change again. Continuing always creates a new run with the same `graph_thread_id`. A partial unique index allows one `queued` or `running` run per chat, because LangGraph does not lock threads.

| What happens                                 | What we do                                                                         | Same run? |
| -------------------------------------------- | ---------------------------------------------------------------------------------- | --------- |
| The LLM call fails briefly                   | `ModelRetryMiddleware` repeats the call twice. Our own graphs use `RetryPolicy`    | Yes       |
| The worker dies or is restarted              | Another worker continues from the checkpoint                                       | Yes       |
| The user answers an interrupt                | Later: a new run with `resume`                                                     | No        |
| The user continues a cancelled or failed run | Later: a new run with `serch.continueRunId`                                        | No        |
| The user asks something else instead         | New run and new graph thread; the open interrupt is marked `cancelled` in `resume` | No        |

### Claiming a run

1. The worker claims a run that is `queued`. In one `UPDATE` it makes the run `running`, sets a lease and increases `attempt`.
2. While it works, it renews the lease every few seconds. The same query tells it whether the user cancelled the run.
3. On shutdown it stops the graph. Then it puts the run back to `queued` and writes an outbox message in one transaction, so that another worker continues at once. A job that arrives during shutdown goes back to the queue unclaimed.
4. If it cannot renew its lease, it stops. It may save an answer only while the run is `running` and `attempt` is still its own.
5. The sweeper looks for runs without a worker. A run whose lease expired becomes `queued` again and gets a new outbox message, or `failed` after three attempts. A run that has been `queued` for more than five minutes also gets a new message, because its job may be lost. If the user asked to cancel a run that no worker holds, the sweeper marks it `cancelled`. Its partial answer is then not saved, because only a worker copies the events to Postgres.

Dramatiq only delivers the job. Its own retries are off for runs, because our table already decides. Its recovery of dead workers is not enough: it can take many minutes and does not count attempts. Its time limit cancels a job and allows it only a second to clean up, so our own deadline stops the graph and Dramatiq's limit is set well above it.

**Cancelling** stops the graph at once, by cancelling the task that streams it. The worker notices it when it renews its lease, within about three seconds. LangGraph's `RunControl.request_drain()` would stop only between nodes, so an LLM call that has started would still finish. Stopping in the middle is safe, because each checkpoint is saved before the next step begins.

### Events

Agents' output follows [AG-UI 1.0](https://docs.ag-ui.com/spec/1.0/index.md):

| What happens             | AG-UI event                                                                                            |
| ------------------------ | ------------------------------------------------------------------------------------------------------ |
| Run starts               | `RUN_STARTED`                                                                                          |
| Reasoning of the model   | `REASONING_START`, `REASONING_MESSAGE_START`, `_CONTENT`, `_END`, `REASONING_END`                      |
| Text of an answer        | `TEXT_MESSAGE_START`, `_CONTENT`, `_END`                                                               |
| Tool call and its result | `TOOL_CALL_START`, `_ARGS`, `_END`, then `TOOL_CALL_RESULT`                                            |
| A researcher works       | `SUBAGENT_STARTED`, then `SUBAGENT_FINISHED` or `SUBAGENT_ERROR`. Its events carry its `subagentRunId` |
| The plan of `planned`    | `ACTIVITY_SNAPSHOT`, `ACTIVITY_DELTA`                                                                  |
| Citations                | `metadata["serch.citations"]` on the `TEXT_MESSAGE_END` of an answer or a researcher's findings        |
| Run ends                 | `RUN_FINISHED` with outcome `success`, `interrupt` or `cancelled`                                      |
| Run fails                | `RUN_ERROR` with a stable `code`                                                                       |

Citations are metadata because AG-UI attaches metadata to the message itself. A `CUSTOM` event belongs to no message, and a client may ignore it.

The official client enforces the order: everything opened must be closed before `RUN_FINISHED`, nothing may follow it, and an optional field is left out rather than `null`. The Python package does not check this. So we keep a few recorded streams in the repository. A backend unit test checks that the mapper still produces them, and a client test sends them through the real client.

**Decision: we write the LangGraph → AG-UI mapper ourselves**, using the types and encoder from `ag-ui-protocol`. The official `ag-ui-langgraph` (0.2.0) does not only translate events, it also runs the graph. It has no option for when checkpoints are saved, for continuing after a crash or for cancelling between nodes. It uses one ID for the chat and the graph thread, and it ends the run before we can save the answer. It can keep parallel researchers apart, but recognizes their exact start and end only for the `task` tool of Deep Agents. The cost is a mapper to maintain. It reads `graph.astream(version="v2", subgraphs=True)`. The `research` tool puts its call ID into the metadata of its researcher, and the mapper uses it to tell researchers apart.

### From worker to browser

The worker appends each event to one Redis Stream per run. The API reads that stream and forwards it. A run is never tied to the request that started it.

**The connection drops or the page is reloaded.** AG-UI does not define reconnecting, so `GET /runs/<id>/events` is our own addition. It always sends the log from the first event, because an AG-UI stream may not begin in the middle. The client then builds its view of the run again. It cannot skip the events it already has, because the stored events of a finished run are joined and their positions differ.

**The worker dies mid-sentence.** Its unfinished node runs again and writes different text. The next worker first repairs the log:

1. Read the log and find what is still open.
2. End the open messages, tool calls and researchers.
3. Mark the messages and tool calls that end this way with `metadata["serch.discarded"]`. Our client removes them, so the half sentence disappears from the screen. A `MESSAGES_SNAPSHOT` could do this too, but would have to repeat everything that stays.
4. Continue with new message and subagent IDs, which the mapper creates itself. Do not send `RUN_STARTED` again, unless Redis lost the log and it is empty.

**The run ends.** Save the answer, the events and the new status in one transaction, _then_ publish the last event. If the worker dies between the two, the API notices that Postgres says the run is over and sends the final event itself. It does the same for a run cancelled while still `queued`.

**An earlier question without an answer** stays in the history for the model, with a note that it was not answered. Without the note, the model answered it together with the next question.

**Cleaning up:** never shorten the log of an active run, because every reader starts at its first event. It expires one hour after the run ends, or a day after its last event if no worker ends it. Once a run has ended, new readers get the events stored in Postgres.

**Decision: the events of a finished run stay in Postgres,** in `runs.events`. Reasoning, tool calls and researchers are then still visible in an old chat, and the client shows them with the same code as a live run. The many small pieces of one text are joined into one event first. The cost is a table that grows with each answer, so the size of stored tool results needs a limit once search tools exist. A run that ended without a living worker may have no events. `messages` stays the only source for the history given to a new run.

| Choice             | Decision                                             | Why                                                                                                                                                                               |
| ------------------ | ---------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Event format       | AG-UI, not our own                                   | A specified format with a tested client; other AG-UI interfaces can be tried later                                                                                                |
| Redis delivery     | Streams, not pub/sub                                 | Streams keep events, so a reloaded page can catch up                                                                                                                              |
| Browser connection | SSE through `fetch`, not `EventSource` or WebSockets | AG-UI starts a run with a POST, which `EventSource` cannot send. Our client must reconnect by itself                                                                              |
| Job queue          | Dramatiq, not Celery or Procrastinate                | Smaller than Celery, and runs async jobs, which suit work that mostly waits for the LLM. Procrastinate would replace the outbox, but it is looking for maintainers. See section 4 |

**Ingestion does not use any of this.** It has no chat, and AG-UI events require one. The status is a column on the document, and the client asks for it every few seconds while something is unfinished. Dramatiq's retries are off here too, because the `documents` table counts the attempts.

**Tested, and not tested.** The integration tests run the relay and the worker as real processes and kill or stop them during a job, run four relays at once, and let workers race for one run. They use fake models. By hand, with the real model and a browser, we tried parallel researchers, reloading the page during an answer, killing the worker during research, cancelling, and restarting the API and the worker. Not tested: many users at once, very long chats, and a deployment with HTTPS. Versions used: LangGraph 1.3.6, `langgraph-checkpoint-postgres` 3.3.0, Dramatiq 2.2.1, `ag-ui-protocol` 1.0.0, `@ag-ui/client` 1.0.7.

**Read:** [AG-UI run lifecycle](https://docs.ag-ui.com/spec/1.0/events/lifecycle.md) · [AG-UI interrupts](https://docs.ag-ui.com/spec/1.0/basic/patterns/interrupt-resume.md) · [AG-UI subagents](https://docs.ag-ui.com/spec/1.0/events/subagents.md) · [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) · [Server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events) · [Dramatiq](https://dramatiq.io/guide.html)

**Check yourself:** the user closes their laptop mid-answer, the worker is killed a minute later, and the user returns after five minutes. Trace what happens, and name the store that each step relies on.

## Block 10: Web interface

**Job:** project list, documents with status, chat, live agent activity and clickable citations.

**Decision:** a React client in `client/`, built with Vite and TypeScript. TanStack Router handles pages, TanStack Query holds server data, and zustand holds the little state that belongs only to the browser. It costs a second toolchain, but suits live agent activity better than HTML templates on the server. Types are written by hand for now. Once there are more endpoints, they should be generated from the backend's Pydantic models, so the two sides cannot drift apart unnoticed. Event and message types already come from `@ag-ui/core`.

**Decision: `@ag-ui/client` without a chat framework.** It reads and checks the stream and builds the messages; we build the UI with shadcn.

| Option              | Size (gzip)     | You gain                                        | You pay                                     |
| ------------------- | --------------- | ----------------------------------------------- | ------------------------------------------- |
| **`@ag-ui/client`** | 84 KB           | Full control over how parallel researchers look | We build the chat UI                        |
| assistant-ui        | 193 KB          | Ready-made chat, also accepts our agent class   | Its structure and state                     |
| CopilotKit          | 299 KB and more | Most features                                   | A large dependency tree and its own runtime |

**Decision: panes with `react-resizable-panels`.** Its `Workspace` component has tabs, splits, resizing and drag and drop, and it keeps the content of a tab alive while the tab moves. shadcn's `Resizable` uses the same library. The alternative was Atlassian's Pragmatic drag and drop, which only reports drags, so we would have to build the layout, the drop zones and the moving of live content ourselves.

**Decision: PDFs with the viewer of PDF.js.** It draws only the pages near the visible ones and makes their text selectable. We add zoom buttons, zooming with a pinch and the marks of citations, and nothing else.

**Decision: show how an answer came about, with shadcn's chat components.** The user sees the model's thinking, every tool call and every researcher, live and later in old chats.

| What the user sees                 | Component                                             | Built from                                        |
| ---------------------------------- | ----------------------------------------------------- | ------------------------------------------------- |
| The chat                           | `MessageScroller`                                     | Stored runs and the live run                      |
| Question and answer                | `Message`, with a `Bubble` around the question        | `TEXT_MESSAGE_*`                                  |
| Thinking                           | `Trace` line that opens to the text                   | `REASONING_*`                                     |
| Tool call: running, done or failed | `Trace` line that opens to the input and result       | `TOOL_CALL_*`                                     |
| Researchers started together       | A block with a row for each, that opens to its steps  | `SUBAGENT_*`, and events with its `subagentRunId` |
| Prompt, send and cancel            | `InputGroup`                                          | -                                                 |
| "Cancelled" and errors             | `Marker`                                              | `RUN_FINISHED`, `RUN_ERROR`                       |

- Thinking, tool calls and researchers appear above the answer in the order in which they started. Each is one line until the user opens it. Researchers that work in parallel share a block with a row for each question. Dots jump in the row while the researcher works, and a telescope takes their place when it is done. They belong together if their tool calls have the same `parentMessageId`.
- A new question moves to the top and its answer grows below it. The page does not follow the end of the text, so you can read from the beginning. A chat opens at its latest question.
- While the model thinks and there is no text yet, the running line shows that something is happening.
- An old answer loads its events from `GET /runs/<id>/events` when the user opens its details, and shows them with the same components.
- Answers and thinking are rendered by `components/markdown.tsx`. Tool results are shown as plain text, because they are untrusted.
- The `shadcn` skill has the rules in `rules/chat.md`. Its examples use the Vercel AI SDK, but our data comes from `@ag-ui/client`.

**How it fits in**

- `RunAgent` extends `HttpAgent` in `integrations/agent/`. It sends the session cookie, turns problem details into `ApiError`, and reconnects through `GET /runs/<id>/events`.
- TanStack Query owns the stored runs. A zustand store holds only the live run of each open chat. When a run ends, the client loads the stored runs again.
- `runAgent()` also resolves when a run fails or is cancelled, so read the final event, not the promise.
- `abortRun()` only closes the connection. Cancelling a run needs `POST /runs/<id>/cancel`.

**Read:** [AG-UI client](https://docs.ag-ui.com/sdk/js/client/overview)

**Check yourself:** why does the live run live in zustand, although it comes from the server?

---

## 5. Follow one question through the system

This is the finished product, with documents. [The overview](overview.md#one-question-step-by-step) follows a question through today's code.

1. The browser creates a run ID and sends "Do these documents agree on X?" to `POST /chats/<id>/runs`.
2. `auth` identifies the user; `projects` confirms that the chat is theirs.
3. `runs` saves the message, a `queued` run and an outbox message in one transaction. The relay adds the job to Redis. The response stays open and forwards the run's Redis Stream.
4. A worker claims the run and publishes `RUN_STARTED`. It builds the graph, and passes the project as context for the tools.
5. The selected workflow runs its graph. Researchers call `knowledge`, which searches LanceDB and Postgres. LangGraph saves a checkpoint after each step.
6. The mapper turns LangGraph's output into AG-UI events. They go into the Redis Stream, then through the API to the browser.
7. The worker saves the answer, its citations, the events and the status `completed` in one transaction, then publishes `RUN_FINISHED`.
8. The browser loads the stored messages and drops the live copy.

## 6. Build order

Each milestone works on its own and teaches one main idea.

| #   | Build                                                                       | You learn                                                              | Finished when                                                                                                     |
| --- | --------------------------------------------------------------------------- | ---------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| 1   | Foundation, email login, projects and chats                                 | Project structure, dependency injection, SQL, migrations, web security | User A can create a project and a chat, and user B cannot reach them                                              |
| 2   | LLM gateway and one agent without tools, asked from the terminal            | Models, LangGraph, streaming                                           | The model's answer appears in the terminal word by word                                                           |
| 3   | Outbox, relay and worker; runs with leases, checkpoints and an AG-UI stream | Reliable background work, resumability, protocols                      | Killing the worker _and_ reloading the stream mid-answer still gives one complete answer                          |
| 4   | Chat page with live answers, cancel and continue                            | Live client state                                                      | A question is answered live with its thinking, tool calls and researchers, and a cancelled run can be continued   |
| 5   | Document ingestion: parse, chunk, embed and search                          | Retrieval                                                              | Killing the relay or worker during ingestion loses nothing, and searching a real document returns the right chunk |
| 6   | Search tools for the agent, and citations                                   | Tools, provenance                                                      | Clicking a citation shows its chunk                                                                               |
| 7   | `parallel`, then `planned`, then `deep` workflows; the first interrupt      | Multi-agent design, Strategy, interrupts                               | All four workflows are compared on the same questions                                                             |
| 8   | Subject graph                                                               | Extraction, entity resolution                                          | A question across documents uses graph facts                                                                      |

Milestones 1 to 3 are finished. Milestone 4 is finished except for continuing a cancelled run. Milestone 5 is finished except for the evaluation questions. Milestone 6 is finished.

**Decision: chat before documents.** Streaming that survives crashes is the riskiest part, so we build it early, and ingestion later uses the same outbox and worker.

The `research` workflow, in which the agent itself decides to start researchers, came before milestone 4. The chat page therefore had real tool calls and researchers to show. Without search tools they know only what the model knows, so this proves the streaming and the display, not better answers.

Create each port in the milestone that first needs it, not all of them at the start.

From milestone 5, keep about 15 questions with known answers for one set of documents. This is the evaluation from section 4. Run it after each change to chunking, models or agents. Without it, you cannot tell whether a change helped.

**In every milestone,** not at the end:

- Every call to another system has a timeout.
- Logs are structured and carry the run or document ID, but never login codes, tokens or document text.
- Every process stops cleanly on `SIGTERM`: it finishes or hands over its work.
- Every failure in the tables above has an integration test that causes it.

**Before the first deployment:** a check of the file storage and the upload links against a real bucket, a new look at whether the AWS SDK v4 has left its preview, separate database roles for migrations and the app, HTTPS and cookies across subdomains, a limit per IP address, a production mail server, tested backups of Postgres and the uploaded files, and alerts for old outbox messages and failed runs.

## 7. Still open

- PDF parsing: Docling was tried on one paper. Try two or three more, one of them with many tables, before relying on the cleanup.
- Interrupts: should `planned` always show its plan for approval, or only when asked? Approval makes runs harder to compare, so comparisons need it switched off.
- Reconnecting: AG-UI is discussing a standard ([issue 2105](https://github.com/ag-ui-protocol/ag-ui/issues/2105)). If it arrives, it may replace `GET /runs/<id>/events`.
