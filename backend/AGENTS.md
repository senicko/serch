# Check your work

Run these from `backend/`.

- `uv run ruff format`, `uv run ruff check`, `uv run ty check` and `uv run lint-imports`.
- `uv run pytest tests/unit` needs no services. `uv run pytest` runs all tests and needs `docker compose up --detach --wait`.
- After you add a migration, run `./scripts/migrate.sh` and commit `db/schema.sql` with it. CI fails if they differ.
- The relay and the two workers do not reload changed code. Restart them.

# Naming

| Kind                     | Pattern                           | Example                   |
| ------------------------ | --------------------------------- | ------------------------- |
| Service                  | `*Service`                        | `AuthService`             |
| Repository Protocol      | `*Repo`                           | `AuthRepo`                |
| Unit of work Protocol    | `*UnitOfWork`                     | `AuthUnitOfWork`          |
| Implementation           | Technology or strategy + Protocol | `PostgresAuthRepo`        |
| Domain exception         | `*Error`                          | `TooManyLoginCodesError`  |
| Request body             | `*Request`                        | `RequestLoginCodeRequest` |
| Service or repo variable | Keeps the suffix                  | `auth_service`            |

# Layers

- `transport` → `application` → `domain`. `infrastructure` implements the Protocols in `application/*/ports.py`.
- `agents` sits beside `transport` and `infrastructure`, and imports only `application` and `domain`. It uses LangGraph directly: no Protocol around graphs, checkpointers or chat models. Outside `agents`, only `infrastructure/persistence/postgres/checkpoints.py` imports LangGraph and only `infrastructure/llm/openrouter.py` imports LangChain. `cmd/worker.py` connects what they create.
- Build agents with LangChain's `create_agent`, not Deep Agents. This wins over the `langchain-build-agent` skill. The reason is in `docs/decisions.md`.
- Create chat models only with `create_chat_model`. `ChatOpenRouter` alone takes a cut-off answer as complete and retries for up to an hour.
- Every workflow is a graph that takes `messages` and ends with the answer as its last message.
- Agent tools live in `agents/tools/`, one module per subject, and are listed in `create_agent_tools`. A tool that needs the project is created with it and never asks the model for it. The model reads their name, docstring and types. Raise `ToolException` only with a message meant for the model.
- Only `agents/ag_ui/` turns LangGraph output into AG-UI events. If its output changes on purpose, record the streams again as `tests/unit/agents/test_recorded_streams.py` says.
- `dependencies.py` chooses the concrete classes for the web process. Routes receive them through its `*Dep` aliases, such as `AuthServiceDep`.
- Controllers call services only. Services have no Protocol, because each has one implementation. SQL only in repositories. Repositories never commit.
- One unit of work per service, exposing only the repositories it needs.
- No email, HTTP, LLM, Redis, S3 or LanceDB calls inside a unit of work.
- Start background jobs only through the outbox, in the same transaction as the change. Only the relay uses `JobQueue`.
- Every job is safe to run twice. Its message holds IDs, never content or secrets.
- Document a method on its Protocol, if it has one, and not on the implementation.

# Async

- Everything that waits is `async def`, from the route to the driver. A blocking call would stall every other request, so use an async library, or `asyncio.to_thread` if there is none.
- Routes and dependencies are `async def` even if they await nothing. FastAPI runs a plain `def` in a thread on every request.
- Open pools and other connections in a dependency with `scope="lifespan"`, never when a module is imported or an object is built.

# Postgres

These rules win over the `supabase-postgres-best-practices` skill where the two differ.

- IDs that the database generates are `uuid DEFAULT uuidv7()`, not `bigint` identity. The function is built into Postgres 18, so do not add the `pg_uuidv7` extension.
- Assign SQL to a variable named `sql` before the `with` block, then pass it to `execute`. If a function has several statements, use names such as `project_sql` and `chat_sql`. This applies to tests too.
- Every query for a user's data checks the owner through `projects.user_id`.
- Migrations add constraints with a plain `ALTER TABLE`, without a `DO` block that checks whether they exist. dbmate runs each migration once.

# API errors

- RFC 9457 problem details. Controllers raise `Problem`.
- `type` is stable; do not rename it. `detail` tells the user what to do next.

# Python formatting

- Blank line before and after `with`, `if`, `for` and `try` blocks.
- Blank line before and after multi-line statements.
- Blank line before a final `return`, except for an early return inside an `if` or in a little util function.
- No blank line between an assignment and the `if` or `assert` that checks it.
- Write each `key: value` pair of a dictionary that represents a JSON object on its own line.

# Python comments

- Docstrings only, written as reference documentation: behaviour, return value, raised exceptions.
- Start multiline docstrings on the line below the opening `"""`. Keep one-line docstrings on a single line.
- Leave a newline after `"""` comment of function bodies.
- Document a field with a docstring on the line below it.
- No inline comments, narration or rationale.

# Tests

- `tests/unit`: no database, network, Docker or Docling. Runs on every pull request. Mock services and Protocols with `create_autospec(..., instance=True)`. Mirror the source: `src/serch/application/auth/service.py` → `tests/unit/application/auth/test_service.py`.
- `tests/integration`: real services and libraries; may be slow. Required for SQL, locks and constraints. Not run on pull requests, so run them before committing backend changes.
- No test calls a paid model. Use fixed vectors and LangChain's fake chat models.
- Redis tests empty their database. It is number 1, or the one in `TEST_REDIS_URL`. Two test runs at once need different values of `TEST_REDIS_URL` and `TEST_DATABASE_URL`.
- One adapter per port. No in-memory or fallback adapters, for tests either.
- Tests are `async def` where the code is. A warning fails the test, because a forgotten `await` is only a warning.
- `tests/support`, `tests/unit/support` and `tests/integration/support`: helpers. `conftest.py`: fixtures only, in the narrowest folder that needs them. `tests/conftest.py` also sets the test settings, because importing `serch.cmd.server` reads them.
- Replace a dependency with `monkeypatch.setitem(app.dependency_overrides, ...)`, which undoes itself. Every test shares one `app`.
