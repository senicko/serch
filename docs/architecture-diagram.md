# serch: architecture diagrams

These diagrams show what is built today, how the files are arranged and why. How a question is answered, by which processes and agents, is in [the overview](overview.md). The parts still to come, such as facts, are in [the architecture plan](architecture.md).

## The web process at runtime

Arrows show who calls whom. Services reach infrastructure only through Protocols, which the arrow labels name.

```mermaid
flowchart TB
    subgraph client["Browser (React)"]
        routes["routes/<br/>pages, layouts, loaders"]
        features["features/ auth, projects, documents,<br/>chat, workspace<br/>components, hooks, zustand stores"]
        query["TanStack Query<br/>cache of server state"]
        api["integrations/api<br/>requests, query options, ApiError"]
        agent["integrations/agent<br/>RunAgent, the AG-UI client"]
    end

    subgraph web["Web process (FastAPI)"]
        subgraph transport["Transport"]
            guards["CORS, origin check, problem details"]
            authRouter["auth router<br/>/auth/codes, /auth/session"]
            projectsRouter["projects router<br/>/projects, /chats"]
            runsRouter["runs router<br/>/chats/{id}/runs, /runs"]
            health["/health"]
            currentUser["get_current_user<br/>session cookie to User"]
        end
        subgraph application["Application"]
            authService["AuthService"]
            projectService["ProjectService"]
            runService["RunService"]
            runStreamService["RunStreamService"]
        end
        subgraph infrastructure["Infrastructure"]
            mailer["SmtpMailer"]
            authUow["PostgresAuthUnitOfWork<br/>PostgresAuthRepo"]
            projectUow["PostgresProjectUnitOfWork<br/>PostgresProjectRepo, PostgresChatRepo"]
            runUow["PostgresRunUnitOfWork<br/>PostgresRunRepo, PostgresOutboxRepo"]
            eventLog["RedisEventLog"]
            checkDatabase["check_database"]
            pool["AsyncConnectionPool<br/>1 to 10 connections by default"]
        end
    end

    smtp["SMTP server<br/>Mailpit locally"]
    postgres[("Postgres<br/>users, login codes, sessions,<br/>projects, documents, chats, messages,<br/>runs, outbox messages")]
    redis[("Redis<br/>one stream of events per run")]

    routes -->|compose| features
    routes -->|load data| query
    features -->|read and change data| query
    query -->|runs requests| api
    features -->|ask and follow a run| agent
    api -->|"JSON over HTTP, session cookie"| guards
    agent -->|"AG-UI over SSE, session cookie"| guards

    guards --> authRouter
    guards --> projectsRouter
    guards --> runsRouter
    guards --> health
    authRouter --> currentUser
    projectsRouter --> currentUser
    runsRouter --> currentUser
    currentUser -->|find_user| authService
    authRouter --> authService
    projectsRouter --> projectService
    runsRouter --> runService
    runsRouter --> runStreamService

    authService -->|Mailer| mailer
    authService -->|AuthUnitOfWork| authUow
    projectService -->|ProjectUnitOfWork| projectUow
    runService -->|RunUnitOfWork| runUow
    runStreamService -->|RunUnitOfWork| runUow
    runStreamService -->|EventLog| eventLog
    health --> checkDatabase

    authUow --> pool
    projectUow --> pool
    runUow --> pool
    eventLog -->|read events| redis
    checkDatabase --> pool
    pool -->|SQL| postgres
    mailer -->|email with login code| smtp
```

## The backend layers

Solid arrows are imports, and they point only downwards. Import Linter checks this in CI. Dotted arrows show which classes match a Protocol without importing it.

```mermaid
flowchart TB
    server["cmd/server.py<br/>entry point: the FastAPI app"]
    dependencies["dependencies.py<br/>chooses the real classes, opens the pool"]
    config["config.py<br/>settings from the environment"]
    transport["transport/http<br/>validates input, picks status codes, sets cookies"]
    infrastructure["infrastructure<br/>Postgres, Redis, S3, Dramatiq, SMTP and the model"]
    processes["cmd/worker.py, cmd/ingestion_worker.py, cmd/relay.py<br/>entry points: connect their own classes"]
    agents["agents<br/>LangGraph graphs, tools, executor"]
    service["application/*/service.py<br/>rules, order of steps, when to commit"]
    ports["application/*/ports.py<br/>Protocols for repositories, units of work,<br/>email, the job queue and the event log"]
    domain["domain<br/>models and errors"]

    server --> transport
    server --> dependencies
    server -->|health check| infrastructure
    processes --> infrastructure
    processes --> agents
    processes --> service
    agents --> service
    agents --> ports
    agents --> domain
    transport --> dependencies
    dependencies --> config
    dependencies --> infrastructure
    dependencies --> service
    transport --> domain
    service --> ports
    service --> domain
    ports --> domain
    infrastructure --> domain
    infrastructure -.->|matches the Protocols| ports
```

## The file structure

This is a monorepo. `backend/` and `client/` each keep their own tools and lockfile, and the root holds only what both share, such as `docs/` and `compose.yaml`. One commit can change the API and the client together.

### Backend files

```mermaid
flowchart LR
    backend["backend/"]
    src["src/serch/"]
    db["db/<br/>migrations, schema.sql"]
    tests["tests/"]

    cmd["cmd/<br/>entry points: server, relay,<br/>worker, ingestion_worker"]
    dependencies["dependencies.py<br/>chooses the real classes"]
    config["config.py<br/>settings"]
    transport["transport/http/<br/>auth, projects, runs, cors,<br/>problems, session_cookie"]
    application["application/"]
    infrastructure["infrastructure/"]
    agents["agents/<br/>workflows, executor, tools/, ag_ui/"]
    domain["domain/"]

    applicationBlocks["auth/, projects/, documents/, ingestion/,<br/>knowledge/, runs/, outbox/<br/>ports.py, service.py"]
    email["email/<br/>smtp.py"]
    llm["llm/<br/>openrouter.py, embeddings.py"]
    queue["queue/<br/>dramatiq.py"]
    parsing["parsing/<br/>docling.py"]
    postgres["persistence/postgres/<br/>unit_of_work, auth, projects,<br/>documents, ingestion, knowledge, runs,<br/>outbox, sweeper, health"]
    lancedb["persistence/lancedb/<br/>chunks.py"]
    redis["persistence/redis/<br/>event_log.py"]
    domainBlocks["auth/, projects/, runs/<br/>models.py, errors.py"]

    unit["unit/<br/>mirrors src, no services needed"]
    integration["integration/<br/>real Postgres, Redis, SeaweedFS and Mailpit"]

    backend --- src
    backend --- db
    backend --- tests
    src --- cmd
    src --- dependencies
    src --- config
    src --- transport
    src --- application
    src --- infrastructure
    src --- agents
    src --- domain
    application --- applicationBlocks
    infrastructure --- email
    infrastructure --- llm
    infrastructure --- queue
    infrastructure --- parsing
    infrastructure --- postgres
    infrastructure --- redis
    infrastructure --- lancedb
    domain --- domainBlocks
    tests --- unit
    tests --- integration
```

| Choice                                     | Why                                                                                                                                   | What it costs                                                         |
| ------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| Layers first, then blocks such as `auth`   | The layer decides what a file may import, so one Import Linter contract covers every block.                                           | A change to one block touches several folders.                        |
| `ports.py` next to `service.py`            | A service states what it needs without knowing Postgres or SMTP. Unit tests mock those Protocols.                                     | Each repository method is declared twice.                             |
| `infrastructure/` is grouped by technology | Replacing SMTP changes `email/`, `config.py` and `dependencies.py`, but no service.                                                   | The code of one block is spread over technologies.                    |
| One `dependencies.py`                      | It is the only place that chooses concrete classes. Routes ask for a service, and FastAPI passes the object.                          | `transport` imports it, so it depends on `infrastructure` indirectly. |
| A small `server.py`                        | It shows the whole app at a glance: its middleware, error handling and routers. The worker and the relay have their own entry points. | Importing it reads the settings, so tests set them first.             |
| `db/` outside `src/`                       | dbmate applies the migrations, not the app. CI checks that they match `schema.sql`.                                                   | SQL lives in two places, migrations and repositories.                 |
| `unit/` and `integration/` are separate    | Unit tests run on every pull request without Docker. Integration tests need real services.                                            | Locks and constraints are not tested on pull requests.                |

### Client files

```mermaid
flowchart LR
    client["client/"]
    src["src/"]
    tests["tests/<br/>mirrors src"]

    start["main.tsx, router.tsx<br/>entry point, query and router setup"]
    routes["routes/<br/>one folder per URL"]
    features["features/"]
    integrations["integrations/<br/>api/, agent/"]
    components["components/<br/>generic building blocks"]
    helpers["hooks/, lib/<br/>helpers without a subject"]

    login["login/"]
    app["_app/<br/>layout for logged-in users"]
    pages["index, projects/$projectId/,<br/>chats/$chatId/"]
    featureFolders["auth/, projects/, documents/,<br/>chat/, workspace/<br/>components, hooks, store"]
    resources["api/: auth/, projects/, chats/, runs/<br/>requests.ts, queries.ts"]
    ui["ui/<br/>shadcn primitives"]

    client --- src
    client ---- tests
    src --- start
    src --- routes
    src --- features
    src --- integrations
    src --- components
    src --- helpers
    routes --- login
    routes --- app
    app --- pages
    features --- featureFolders
    integrations --- resources
    components --- ui
```

| Choice                                          | Why                                                                                                                                         | What it costs                                               |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| `features/` is grouped by subject               | Everything about logging in is in one folder. A feature never imports another feature, so each can change alone.                            | Code that two features need has to move to a shared folder. |
| `routes/` only loads data and composes features | TanStack Router turns the folders into URLs, so a page is found by its address.                                                             | Reading one page means opening its features too.            |
| All requests go through `integrations/`         | Components never call `fetch`. A cache key sits next to the request it belongs to.                                                          | A new endpoint needs a request and often a query.           |
| Features do not match the API folders           | API folders follow the resources of the backend. Features follow what the user does: `projects` manages chats, `chat` is about an open one. | You look for a chat in two features.                        |
| `components/ui/` is separate from `components/` | shadcn files stay as they are shipped, so they are easy to update.                                                                          | Two places to look for a component.                         |
| `-components/` next to a route                  | Layout that only one page uses stays with that page. The dash tells the router to skip the folder.                                          | It has to move when a second page needs it.                 |

## One request: start a chat

Other requests to `/projects` and `/chats` take the same path. Each service call uses its own unit of work, which is one transaction.

```mermaid
sequenceDiagram
    actor user as User
    participant client as Client
    participant http as transport/http
    participant auth as AuthService
    participant runs as RunService
    participant db as Postgres

    user->>client: Send the first question
    client->>http: POST /projects/{id}/chats with the question and a run ID
    http->>http: Check the origin
    http->>auth: find_user(token)
    auth->>db: Look up the session by token hash
    db-->>auth: User or nothing
    auth-->>http: User or None

    alt No valid session
        http-->>client: 401 login-required
        client->>user: Show the login page
    else Logged in
        http->>runs: start_chat(user_id, project_id, run_id, question, workflow)
        runs->>db: Insert the chat if the user owns the project
        alt No such project
            runs-->>http: ProjectNotFoundError
            http-->>client: 404 project-not-found
        else Chat inserted
            runs->>db: Insert the run, the question and two outbox messages
            runs->>db: Commit
            runs-->>http: Chat
            http-->>client: 201 with the chat
            client->>client: Update the TanStack Query cache
            client->>user: Open the chat and follow its run
        end
    end
```
