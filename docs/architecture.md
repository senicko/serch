# serch: architecture and learning plan

Users create a project, upload papers to it, and open chats in which agents research those papers.

Each block below has the same parts: its job, the decision, what we give up, what to read, and a check that you understand it. Read sections 1–4 first, then each block just before building it.

## 1. The shape of the system

One Python codebase, started as two kinds of process:

```text
Browser
  │  HTTP + SSE
  ▼
WEB PROCESS (Flask)                      WORKER PROCESS (Dramatiq)
  auth → api → projects                    ingestion      agents
              → runs ──── Redis queue ───────►  │            │
              ◄────────── Redis Stream ─────────┴── events ──┤
                                                             │
                 Postgres ◄── both ──► LanceDB        llm ◄──┘──► OpenRouter
```

**Decision: a modular monolith.** Blocks are Python packages with clear boundaries, not network services.

| Option | You gain | You pay |
|---|---|---|
| One unstructured app | Fastest start | Everything ends up depending on everything |
| **Modular monolith** | Clear boundaries, simple debugging | Boundaries need discipline |
| Microservices | Independent deployment | Network failures, versioned APIs, harder local setup |

The worker is separate because its work is slow, not because it is a different block.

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
    auth/
  application/       use cases, and Protocols for what they need
    auth/            service.py, ports.py
  infrastructure/    implementations of those Protocols
    email/
    persistence/postgres/
  transport/         ways into the app
    http/            Flask routes, CORS, request parsing
  config.py          settings, read once at startup
  bootstrap.py       builds the real classes and connects them
  web.py             entry point: Flask
  worker.py          entry point: Dramatiq (later)
```

Imports point only downwards:

```text
web, worker → bootstrap → transport, infrastructure → application → domain
```

Import Linter checks this in CI. The blocks still to come (`projects`, `runs`, `ingestion`, `knowledge`, `agents`) each get a folder in the layers they need:

| Block | May use | Must not know about |
|---|---|---|
| `api` | auth, projects, runs | LanceDB, LangChain |
| `runs` | Redis, projects | Flask, how agents work |
| `ingestion` | knowledge, llm, projects | Flask, agents |
| `agents` | knowledge, llm | Flask, Redis |
| `knowledge` | LanceDB, Postgres, an `Embedder` it is given | OpenRouter, agents, chats |
| `llm` | OpenRouter | everything else |

At runtime, `worker.py` takes a job, calls `agents` or `ingestion`, and passes the resulting events to `runs`. `bootstrap.py` decides which concrete implementations they receive. So `agents` can be tested without Redis or Flask.

The layer rules are in `pyproject.toml`; see [Import Linter](https://import-linter.readthedocs.io/en/stable/). Rules between blocks are added as the blocks appear.

## 3. Data: what lives where

| Store | Holds | If lost |
|---|---|---|
| Disk (`data/files/`) | Original uploads | Cannot be recovered |
| Postgres | Users, projects, chats, messages, runs, subject graph, agent checkpoints | Cannot be fully recovered |
| LanceDB | Chunks and vectors | Rebuild from the files |
| Redis | Job queue, live event streams | Active runs fail; finished answers are safe |

```text
user ─< project ─┬─< document ─< chunk (LanceDB)
                 │                 ▲
                 │                 └── evidence >─ fact ─ entity
                 └─< chat ─┬─< message
                           └─< run
```

Three rules:

1. **Documents belong to projects, never to chats.** Every chat in a project sees the same corpus.
2. **`project_id` comes from the server.** The LLM can choose what to search for, never which project to search.
3. **Every fact points to its evidence.** A fact without a source chunk is not stored.

## 4. Design patterns

### Ports and adapters

A **port** is a small interface describing what our code needs. An **adapter** implements it with a particular technology.

```python
# application/knowledge/ports.py: what we need
class ChunkIndex(Protocol):
    def search(self, project_id: UUID, query: str, limit: int) -> list[ChunkHit]: ...


# infrastructure/persistence/lancedb/chunks.py: one way to provide it
class LanceChunkIndex:
    def __init__(self, db: DBConnection, embedder: Embedder) -> None: ...
    def search(self, project_id: UUID, query: str, limit: int) -> list[ChunkHit]: ...
```

`LanceChunkIndex` does not inherit from `ChunkIndex`. With `Protocol`, matching methods are enough, and ty checks the match.

**Decision: the application layer uses a Protocol for everything outside it.** Without one, a service would have to import infrastructure. Services have a Protocol too, so controllers can be tested with a mock service.

| Port | Owned by | Real adapter | Other adapter | Why it earns a port |
|---|---|---|---|---|
| `DocumentParser` | ingestion | PyMuPDF | Docling | We plan to compare them |
| `FactExtractor` | ingestion | Mistral Flash | Fixed facts | Paid and unpredictable |
| `Embedder` | knowledge | OpenRouter | Fixed vectors | Paid; we may switch models |
| `ChunkIndex` | knowledge | LanceDB | In-memory list | Lets us test agents without a database |
| `ResearchWorkflow` | agents | Single agent | Parallel, planned graph, Deep Agents | Comparing them is the research subject |
| `EventLog` | runs | Redis Streams | In-memory list | Lets us test streaming logic without Redis |
| `JobQueue` | runs | Dramatiq | Run immediately | Lets us test the API without a worker |
| `Mailer` | auth | SMTP | In-memory list | Lets us test login rules without a mail server |
| `AuthUnitOfWork`, `AuthRepo` | auth | Postgres | None | Keeps psycopg out of the service |

**No port for these:**

- **Chat models.** LangChain's `BaseChatModel` already is that interface. Wrapping it again would hide useful features.
- **Flask.** It is already an outer layer that calls our code.

A port hides which *library* we use, not every difference. Ingestion still has to know that a newly written chunk may not be visible immediately.

Read: [Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture) (the original article) · [Python Protocols](https://typing.python.org/en/latest/spec/protocol.html)

### Dependency injection

An object receives what it needs instead of creating it. This is how the right adapter reaches the code.

```python
# bootstrap.py: the only place that chooses concrete classes
def build_worker(settings: Settings) -> WorkerServices:
    embedder = OpenRouterEmbedder(settings.openrouter_api_key, settings.model_embedding)
    index = LanceChunkIndex(lancedb.connect(settings.lancedb_path), embedder)
    model = build_chat_model(settings)
    workflows = {
        "single": SingleAgentWorkflow(model, index),
        "planned": PlannedGraphWorkflow(model, index),
    }
    return WorkerServices(workflows=workflows, events=RedisEventLog(settings.redis_url))
```

This single place is called the **composition root**. The web process has its own `build_web`, because it does not need agents or a parser.

| Option | You gain | You pay |
|---|---|---|
| Global objects | Least typing | Hidden dependencies, awkward tests |
| **Plain constructor arguments** | Visible, checked by ty, no magic | Some wiring code |
| DI container library | Less wiring in very large apps | Another framework to learn; harder to trace |

**Lifetimes matter as much as wiring:**

| Lives for | Objects |
|---|---|
| The process | Settings, database engine, LanceDB connection, Redis client |
| One request or job | Database connection from the pool, current user |
| One agent run | Agent tools with `project_id` already fixed inside |

Call `build_worker` *inside* each worker process, so that connections are not copied between processes.

Read: [Dependency Injection](https://martinfowler.com/articles/injection.html) · [Composition Root](https://blog.ploeh.dk/2011/07/28/CompositionRoot/) · [DI in Python](https://www.cosmicpython.com/book/chapter_13_dependency_injection)

### Layers and transactions

| Part | Job | Must not |
|---|---|---|
| Controller (`transport/http/`) | Validate input, choose status codes, set cookies | Contain rules or SQL |
| Service (`application/*/service.py`) | Rules, order of steps, when to commit | Contain SQL or know about HTTP |
| Unit of Work (`infrastructure/persistence/postgres/`) | One transaction and the repositories that share it | Contain rules |
| Repository (same file) | SQL in, typed objects out | Commit or make decisions |

```python
with self.unit_of_work() as uow:
    uow.auth_repo.mark_login_code_used(login_id)
    uow.auth_repo.add_session(user.id, token_hash, SESSION_LIFETIME)
    uow.commit()
```

This follows [chapter 6 of Architecture Patterns with Python](https://www.cosmicpython.com/book/chapter_06_uow): nothing is saved without `commit()`. We differ in two ways. Services are shared between threads, so they create a new Unit of Work for each operation. Mocks test the order of steps, such as committing before sending an email. Locks, limits and constraints are always tested against real Postgres.

A Unit of Work covers only Postgres. Email, Redis and LanceDB cannot be rolled back, so they are used after the commit.

### Other patterns we use on purpose

| Pattern | Where | Problem it solves |
|---|---|---|
| **Strategy** | `DocumentParser`, `ResearchWorkflow` | Swap approaches and compare them with the same questions |
| **Factory** | `create_app()`, `make_tools(project_id)` | Build objects with the right settings or scope |
| **Pipeline** | Ingestion | Small steps that can be tested and retried separately |
| **State machine** | Run and document status | Prevents impossible changes, such as `cancelled → running` |
| **Producer–consumer** | Web, queue, worker | Slow work does not block a request |
| **Append-only log** | Redis Stream per run | A reader can disconnect and catch up |
| **[Idempotent consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html)** | Ingestion jobs | Running a job twice gives the same result |
| **[Anti-corruption layer](https://learn.microsoft.com/en-us/azure/architecture/patterns/anti-corruption-layer)** | LangGraph chunks → our `RunEvent` | Library changes stop at the edge |
| **[Orchestrator–workers](https://www.anthropic.com/research/building-effective-agents)** | Planned graph and Deep Agents workflows | Splits research whose steps are not known beforehand |

**One problem to watch: the dual write.** Starting a run saves a row in Postgres *and* adds a job to Redis. If the app crashes between the two, the run stays `queued` forever. The full solution is a [transactional outbox](https://microservices.io/patterns/data/transactional-outbox.html). We start with something simpler: a periodic check that queues old `queued` runs again. The worker must claim a run (`queued → running`) atomically, so a duplicate job does nothing.

### Patterns we leave out

| Pattern | Why not now |
|---|---|
| Fake repositories | They cannot test locks or constraints |
| CQRS and event sourcing | They solve scale and audit problems we do not have |
| Generic `BaseRepository` | Each block needs different queries |

**Check yourself:** you want to try Docling. Which files change, and which must not?

Further reading: [Architecture Patterns with Python](https://www.cosmicpython.com/book/preface), a free online book. It uses more patterns than we do, so read it for the reasoning, not as a checklist.

---

## Block 1: Foundation

**Job:** project setup, settings, code checks and local services.

**Decisions**

- One uv project. [Workspaces](https://docs.astral.sh/uv/concepts/projects/workspaces/) are useful when packages need separate dependencies or releases; ours do not.
- Ruff for formatting and linting, ty for types. ty is younger than mypy and Pyright, so expect some gaps with dynamic libraries.
- Postgres and Redis run in Docker Compose. Flask and the worker run directly, which keeps debugging easy.
- Settings load from environment variables into one typed object. The app refuses to start when one is missing.

**Read:** [uv projects](https://docs.astral.sh/uv/guides/projects/) · [Ruff configuration](https://docs.astral.sh/ruff/configuration/) · [ty configuration](https://docs.astral.sh/ty/configuration/) · [Pydantic Settings](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/)

**Check yourself:** what does `uv.lock` guarantee that `pyproject.toml` does not?

## Block 2: Authentication

**Job:** turn a request into a `user_id`. *Authentication* asks who you are; *authorization* asks whether you may open this project. The second check belongs in `projects`, on every query.

| Option | You gain | You pay |
|---|---|---|
| **Session cookie** | Simple, easy to revoke, works with SSE | Needs CSRF protection |
| JWT in a header | Suits mobile apps and third-party APIs | Hard to revoke; browser `EventSource` cannot send custom headers |
| External provider | No password handling | Another service and OAuth to learn first |

**Decision:** log in with a six-digit code sent by email, then use our own sessions in Postgres. There are no passwords to store or reset, and the first login creates the account. The cost is that login depends on email, and anyone who can read the inbox can log in.

```text
POST /auth/codes    {email}           → 202 {login_id}, code sent by email
POST /auth/session  {login_id, code}  → 201 + session cookie
GET  /auth/session                    → current user, or 401
DELETE /auth/session                  → 204, session deleted
```

| Rule | Attack it limits |
|---|---|
| A code lasts 10 minutes, works once and allows 5 attempts | Guessing |
| 5 codes per email address per hour | Guessing across many codes; flooding an inbox |
| Codes and session tokens are stored only as hashes | A leaked database |
| Cookie is `HttpOnly`, `SameSite=Lax`, `Secure` and named `__Host-` | Script theft, cross-site requests, network snooping, cookies planted by another subdomain |
| Changes are refused unless `Origin` is exactly our app | Cross-site request forgery |

We do not use Flask-Login. It keeps the user ID in a signed cookie, while a row per session lets us end one device's session immediately.

**Domains:** the client and API use separate addresses, locally and in production. Local development uses plain HTTP, so nobody has to install a certificate.

| | Local | Production example |
|---|---|---|
| Client | `http://localhost:5173` | `https://app.service.com` |
| API | `http://localhost:8000` | `https://api.service.com` |

These are different *origins*, so the API needs CORS, but the same *site*, so the login cookie still works. One origin would avoid CORS; separate ones let us host each side independently.

Plain HTTP is accepted only for `localhost`, and there the cookie is not `Secure`, because Safari would refuse it. Test HTTPS and cookies across subdomains before the first deployment: local development does not cover them.

**Before opening this to the public:** add a limit per IP address, plus encryption and a login for the production mail server.

**Email:** in development, Mailpit catches every message and delivers nothing. Tests log in with made-up addresses and read the code through Mailpit's API.

**Read:** [Flask security](https://flask.palletsprojects.com/en/stable/web-security/) · [OWASP sessions](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) · [Mailpit](https://mailpit.axllent.org/docs/)

**Check yourself:** user A is logged in and guesses the ID of user B's project. Which line of code stops them?

## Block 3: API layer

**Job:** validate input, call another block, format the output. No business logic.

```text
POST /projects                      create a project
POST /projects/<id>/documents       upload → 202 + run_id
GET  /projects/<id>/documents       list with ingestion status
POST /projects/<id>/chats           create a chat
POST /chats/<id>/messages           ask → 202 + run_id
GET  /runs/<id>/events              SSE stream
POST /runs/<id>/cancel              stop a run
GET  /chunks/<id>                   source passage for a citation
```

`202 Accepted` means "I have taken the job, but it is not finished."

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

**Trade-off:** Flask is simple and mature, but each open SSE connection occupies a thread. FastAPI would hold many idle connections more cheaply. For a learning project, Flask with a threaded server is enough.

**Read:** [Application factories](https://flask.palletsprojects.com/en/stable/patterns/appfactories/) · [Blueprints](https://flask.palletsprojects.com/en/stable/blueprints/) · [Streaming](https://flask.palletsprojects.com/en/stable/patterns/streaming/)

**Check yourself:** why should `POST /messages` not wait for the answer?

## Block 4: Projects and chats

**Job:** own the ordinary application data and the authorization checks.

**Decisions**

- Postgres rather than SQLite, because the web and worker processes both write.
- Raw SQL through psycopg 3, not an ORM. We learn Postgres itself, see every query, and keep graph queries natural. In return, ty cannot catch a misspelled column, so every query gets a test against a real Postgres database.
- Migrations are plain SQL files run by dbmate. `db/schema.sql` always shows the full current structure.
- Values are always passed as query parameters, never pasted into the SQL text.
- Store chat messages in our own table *and* agent state in LangGraph checkpoints, using the chat ID as `thread_id`. This duplicates some text. In return, the UI does not depend on LangGraph's internal format.

**Read:** [psycopg basics](https://www.psycopg.org/psycopg3/docs/basic/usage.html) · [Query parameters](https://www.psycopg.org/psycopg3/docs/basic/params.html) · [Row factories](https://www.psycopg.org/psycopg3/docs/advanced/rows.html) · [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)

**Check yourself:** what would break if the UI read its messages directly from checkpoints?

## Block 5: LLM gateway

**Job:** provide models by *role*, so no other block names a provider.

```bash
OPENROUTER_API_KEY=...                       # .env only, never committed
MODEL_CHAT=mistralai/mistral-5-flash
MODEL_EXTRACTION=mistralai/mistral-5-flash
MODEL_EMBEDDING=baai/bge-m3
```

OpenRouter listed this on 2026-12-22:

| Model | Role | Context | Price per million tokens |
|---|---|---|---|
| `mistralai/mistral-5-flash` | Chat, extraction | 1,048,576 | $0.084 in / $0.24 out |
| `baai/bge-m3` | Embeddings | 8,194 | $0.01 in |
| `mistralai/mistral-embed-2312` | Embeddings, all-Mistral option | 8,192 | $0.10 in |

Mistral 5 Flash is listed with both tool calling and structured output, which agents and extraction need.

**Why three roles?** "Feature extraction" can mean two things:

- **Extracting entities and facts** produces JSON. Mistral Flash does this.
- **Creating embeddings** produces vectors for search. This needs an embedding model; Flash is a chat model.

**Trade-offs**

- OpenRouter gives us one key and easy comparisons. It also adds a network hop, and providers behind the same model can behave differently.
- Set `require_parameters` so requests only go to providers that support the features we use.
- Set `data_collection: "deny"` if uploaded papers are private.
- Changing the chat model is a settings change. Changing the embedding model means re-embedding every document, because vectors from different models are not comparable.

**To verify when building:** `ChatOpenRouter` is documented for chat. OpenRouter's embeddings endpoint is documented as OpenAI-compatible, but we have not yet tested it through LangChain.

**Read:** [ChatOpenRouter](https://docs.langchain.com/oss/python/integrations/chat/openrouter) · [OpenRouter embeddings](https://openrouter.ai/docs/api_reference/embeddings) · [Provider selection](https://openrouter.ai/docs/guides/routing/provider-selection) · [Structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs)

**Check yourself:** why can we switch chat models mid-conversation but not embedding models?

## Block 6: Document ingestion

**Job:** turn a file into searchable, connected knowledge.

```text
upload → parse → chunk → embed ──► SEARCHABLE → extract facts → resolve entities ──► COMPLETE
```

**Decision: a fixed pipeline, not an agent.** We already know the steps, so an agent would add cost and unpredictability. Use agents where the next step depends on what was just found.

| Choice | Start with | Alternative | Why |
|---|---|---|---|
| PDF parser | PyMuPDF | Docling | PyMuPDF is quick and light, but AGPL or commercially licensed. Docling understands layout and tables better, but is heavier. |
| Chunking | By section, then size | Fixed size | Papers have useful structure |
| Extraction | One call per section | One call per paper | Smaller calls are easier to retry and trace to evidence |

Each step must be **safe to run twice**, because jobs can be retried. Chunk IDs are derived from the document, its version and the chunk position, so a retry replaces rows instead of duplicating them.

**Read:** [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/) · [Docling](https://docling-project.github.io/docling/) · [Structured output in LangChain](https://docs.langchain.com/oss/python/langchain/structured-output)

**Check yourself:** the worker crashes after saving chunks but before marking the job complete. What happens on retry?

## Block 7: Knowledge

**Job:** store and search both graphs. It offers a few plain functions, such as `search_chunks`, `read_chunk`, `find_entity` and `facts_about`.

### Lexical graph, in LanceDB

What the papers *say*: document → section → chunk.

- One database, with one table per embedding model and a `project_id` column. We give up physical separation between projects, but get simpler maintenance.
- Hybrid search: vectors find similar *meaning*, while full-text search finds exact terms such as `BERT-large`.
- Set `read_consistency_interval`; otherwise the web or agent process may not notice newly ingested rows.
- Run `optimize()` after large uploads. New rows are searchable before that, only more slowly.

### Subject graph, in Postgres

What the model *thinks* the papers mean: entities, facts and evidence.

| Option | You gain | You pay |
|---|---|---|
| **Postgres tables** | One database, transactions, familiar SQL | Long graph paths are awkward |
| Neo4j | Natural graph queries | Another database and query language |
| LanceDB tables | Nothing new to run | Weak fit for relationships and frequent updates |

Entity merges ("GPT-4" and "GPT 4") are stored as suggestions that can be undone.

**Read:** [LanceDB consistency](https://docs.lancedb.com/oss/v0-42-1/tables/consistency.md) · [LanceDB guarantees](https://docs.lancedb.com/oss/v0-42-1/basics/guarantees.md) · [Filtering](https://docs.lancedb.com/oss/v0-42-1/search/filtering.md) · [Hybrid search](https://docs.lancedb.com/search/hybrid-search) (Enterprise page, useful for the concept) · [GraphRAG paper](https://arxiv.org/abs/2404.16130)

**Check yourself:** give one question that chunk search answers well, and one that needs the subject graph.

## Block 8: Agents

**Job:** answer research questions using the knowledge tools.

| Agent | Tools | Returns |
|---|---|---|
| Coordinator | Delegation, planning | Final answer with citations |
| Corpus researcher | `search_chunks`, `read_chunk` | Findings and chunk IDs |
| Graph analyst | `find_entity`, `facts_about` | Connections and contradictions |
| Citation checker | `read_chunk` | Supported or unsupported claims |

**How the libraries relate:** LangChain supplies models, tools and a basic agent. LangGraph adds state, checkpoints and streaming. Deep Agents builds on both with planning, files and subagents.

**Trade-off:** subagents keep their reading out of the coordinator's context and can work in parallel. They also use more tokens, and details can be lost in their summaries. So first build *one* agent with search tools and use it as the baseline. Subagents stay only if they give better answers.

**Risks**

- A small model may delegate badly. Model roles let us try a stronger coordinator while researchers stay on Flash.
- Papers are untrusted input and may contain instructions aimed at the model. Our agents get read-only knowledge tools and no shell.
- Runs need limits on steps, time and cost.

**Read:** [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview) · [Subagents](https://docs.langchain.com/oss/python/deepagents/subagents) · [Backends](https://docs.langchain.com/oss/python/deepagents/backends) · [OWASP prompt injection](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)

### Swappable research graphs

The computation graph is what this project studies, so it is a replaceable part. A `ResearchWorkflow` is the *whole team*, from question to final answer, not one agent:

```python
class ResearchWorkflow(Protocol):
    def run(self, question: str, scope: ResearchScope) -> Iterator[RunEvent]: ...
```

Example: *"Tell me about A and B. How do they connect with C?"*

```text
single     question → one agent → answer

parallel   question → split ─┬─ research A ──────────┐
                             ├─ research B ──────────┼→ synthesize → answer
                             └─ research A, B and C ─┘

planned    question → plan ─┬─ research A ─┬→ connect with C → synthesize → answer
                            └─ research B ─┘

deep       question → coordinator ⇄ any subagents it chooses → answer
```

| Workflow | Who decides the graph? | Strength | Weakness |
|---|---|---|---|
| `single` | Nobody; there is one agent | Cheap baseline | One context holds everything |
| `parallel` | Our code; the model only splits the question | Fast, predictable | Branches cannot use each other's findings |
| `planned` | The model, once, as data we can check | Handles dependencies; the graph can be saved | A bad plan harms the whole run |
| `deep` | The model, continuously | Adapts to what it finds | Hard to reproduce; cost varies |

The first three use LangGraph, whose `Send` starts a variable number of parallel workers. The last uses Deep Agents.

For `planned`, the model produces a plan that our code validates (no cycles, no unknown IDs, a maximum number of tasks) and runs:

```python
class ResearchTask(BaseModel):
    id: str
    question: str
    depends_on: list[str] = []
```

**Shared by all workflows:** the knowledge tools, a `Finding` format (claim, chunk IDs, confidence), and limits on steps and cost. The multi-agent workflows also share the researcher and synthesizer prompts where possible. Then a comparison measures the graph rather than different prompts.

**Saved with every run:** workflow name and version, models, the graph that ran, tokens, cost and duration.

**Read:** [LangGraph workflows](https://docs.langchain.com/oss/python/langgraph/workflows-agents), especially parallelization and orchestrator-worker

**Check yourself:** when is one agent with good tools better than four agents? In the example, should the connection task wait for A and B?

## Block 9: Runs and streaming

**Job:** start background work and show its progress live. Uploads and chat answers use the same mechanism.

```json
{"type": "token", "run_id": "...", "task_id": "research-a", "agent": "researcher", "text": "The"}
```

Event types: `status`, `token`, `tool_started`, `tool_finished`, `citation`, `done`, `error`. `task_id` tells apart several researchers running at once. We define this format ourselves, so a LangGraph change does not reach the browser.

| Choice | Decision | Why |
|---|---|---|
| Redis delivery | Streams, not pub/sub | Streams keep events, so a reloaded page can catch up |
| Browser connection | SSE, not WebSockets | Data flows one way and the browser reconnects itself |
| Job queue | Dramatiq | Smaller than Celery; threads suit work that mostly waits for the LLM |

Set retries deliberately: ingestion may retry, but an agent run should not, because that repeats cost and output. Also raise the job time limit for long research.

**Read:** [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) · [Redis pub/sub](https://redis.io/docs/latest/develop/pubsub/) · [Server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events) · [Dramatiq](https://dramatiq.io/guide.html) · [Deep Agents streaming](https://docs.langchain.com/oss/python/deepagents/streaming)

**Check yourself:** the user closes their laptop mid-answer and returns five minutes later. Trace what happens.

## Block 10: Web interface

**Job:** project list, documents with status, chat, live agent activity and clickable citations.

**Decision:** a React client in `client/`, built with Vite and TypeScript. TanStack Router handles pages, TanStack Query holds server data, and zustand holds the little state that belongs only to the browser. It costs a second toolchain, but suits live agent activity better than Flask templates. Types are written by hand for now. Once there are more endpoints, they should be generated from the backend's Pydantic models, so the two sides cannot drift apart unnoticed.

---

## 5. Follow one question through the system

1. The browser sends "Do these papers agree on X?" to `api`.
2. `auth` identifies the user; `projects` confirms that the chat is theirs and saves the message.
3. `runs` creates a run and queues it. The browser receives a `run_id` and opens the event stream.
4. The worker claims the run and builds the agent tools, fixing `project_id` inside them.
5. The selected workflow runs its graph. Researchers call `knowledge`, which searches LanceDB and Postgres.
6. Agent events go through `runs` into a Redis Stream, then through Flask to the browser.
7. The worker saves the final answer and its citations in Postgres, then sends `done`.

## 6. Build order

Each milestone works on its own and teaches one main idea.

| # | Build | You learn | Finished when |
|---|---|---|---|
| 1 | Foundation, email login, projects and chats | Project structure, dependency injection, SQL, migrations, web security | User A can create a project and a chat, and user B cannot reach them |
| 2 | LLM gateway and a small command-line test | Models, tools, structured output | Flash returns valid JSON and an embedding call works |
| 3 | Parse, chunk, embed and search | Retrieval, ports and adapters | Searching a real paper returns the right passage |
| 4 | Runs and streaming with one agent | Queues, Streams, SSE | Reloading mid-answer loses nothing |
| 5 | Chat page with citations | Provenance | Clicking a citation shows its source |
| 6 | `parallel`, then `planned`, then `deep` workflows | Multi-agent design, Strategy | All four workflows are compared on the same questions |
| 7 | Subject graph | Extraction, entity resolution | A cross-paper question uses graph facts |

Create each port in the milestone that first needs it, not all of them at the start.

From milestone 3, keep about 15 questions with known answers for one set of papers. Run them after each change to chunking, models or agents. Without them, you cannot tell whether a change helped.

## 7. Still open

- Embeddings: `bge-m3` (cheaper) or `mistral-embed` (all Mistral)? The test questions can decide.
- PDF parsing: is PyMuPDF good enough for your papers? Compare it with Docling in milestone 3.
