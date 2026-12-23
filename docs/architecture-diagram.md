# serch: architecture diagrams

These diagrams show what is built today, how the files are arranged and why. The parts still to come, such as ingestion, agents and runs, are in [the architecture plan](architecture.md).

## The system at runtime

Arrows show who calls whom. Services reach infrastructure only through Protocols, which the arrow labels name.

```mermaid
flowchart TB
    subgraph client["Browser (React)"]
        routes["routes/<br/>pages, layouts, loaders"]
        features["features/ auth, projects<br/>components, mutation hooks, zustand stores"]
        query["TanStack Query<br/>cache of server state"]
        api["integrations/api<br/>requests, query options, ApiError"]
    end

    subgraph web["Web process (FastAPI)"]
        subgraph transport["Transport"]
            guards["CORS, origin check, problem details"]
            authRouter["auth router<br/>/auth/codes, /auth/session"]
            projectsRouter["projects router<br/>/projects, /chats"]
            health["/health"]
            currentUser["get_current_user<br/>session cookie to User"]
        end
        subgraph application["Application"]
            authService["AuthService<br/>LoginCodeAuthService"]
            projectService["ProjectService<br/>OwnerOnlyProjectService"]
        end
        subgraph infrastructure["Infrastructure"]
            mailer["SmtpMailer"]
            authUow["PostgresAuthUnitOfWork<br/>PostgresAuthRepo"]
            projectUow["PostgresProjectUnitOfWork<br/>PostgresProjectRepo, PostgresChatRepo"]
            checkDatabase["check_database"]
            pool["AsyncConnectionPool<br/>1 to 10 connections"]
        end
    end

    smtp["SMTP server<br/>Mailpit locally"]
    postgres[("Postgres<br/>users, login codes, sessions,<br/>projects, documents, chats, messages")]
    redis[("Redis<br/>in Compose, not used yet")]

    routes -->|compose| features
    routes -->|load data| query
    features -->|read and change data| query
    query -->|runs requests| api
    api -->|"JSON over HTTP, session cookie"| guards

    guards --> authRouter
    guards --> projectsRouter
    guards --> health
    authRouter --> currentUser
    projectsRouter --> currentUser
    currentUser -->|find_user| authService
    authRouter --> authService
    projectsRouter --> projectService

    authService -->|Mailer| mailer
    authService -->|AuthUnitOfWork| authUow
    projectService -->|ProjectUnitOfWork| projectUow
    health --> checkDatabase

    authUow --> pool
    projectUow --> pool
    checkDatabase --> pool
    pool -->|SQL| postgres
    mailer -->|email with login code| smtp
    pool ~~~ redis

    classDef unused stroke-dasharray: 5 5
    class redis unused
```

## The backend layers

Solid arrows are imports, and they point only downwards. Import Linter checks this in CI. Dotted arrows show which classes match a Protocol without importing it.

```mermaid
flowchart TB
    main["main.py<br/>entry point: the FastAPI app"]
    dependencies["dependencies.py<br/>chooses the real classes, opens the pool"]
    config["config.py<br/>settings from the environment"]
    transport["transport/http<br/>validates input, picks status codes, sets cookies"]
    infrastructure["infrastructure<br/>Postgres and SMTP"]
    service["application/*/service.py<br/>rules, order of steps, when to commit"]
    ports["application/*/ports.py<br/>Protocols for services, repositories, units of work and email"]
    domain["domain<br/>models and errors"]

    main --> transport
    main --> dependencies
    main -->|health check| infrastructure
    transport --> dependencies
    dependencies --> config
    dependencies --> infrastructure
    dependencies --> service
    transport --> ports
    transport --> domain
    service --> ports
    service --> domain
    ports --> domain
    infrastructure --> domain
    service -.->|matches AuthService, ProjectService| ports
    infrastructure -.->|matches repositories, units of work, Mailer| ports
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

    main["main.py<br/>entry point"]
    dependencies["dependencies.py<br/>chooses the real classes"]
    config["config.py<br/>settings"]
    transport["transport/http/<br/>auth, projects, cors,<br/>problems, session_cookie"]
    application["application/"]
    infrastructure["infrastructure/"]
    domain["domain/"]

    applicationBlocks["auth/, projects/<br/>ports.py, service.py"]
    email["email/<br/>smtp.py"]
    postgres["persistence/postgres/<br/>unit_of_work, auth, projects, health"]
    domainBlocks["auth/, projects/<br/>models.py, errors.py"]

    unit["unit/<br/>mirrors src, no services needed"]
    integration["integration/<br/>real Postgres and Mailpit"]

    backend --- src
    backend --- db
    backend --- tests
    src --- main
    src --- dependencies
    src --- config
    src --- transport
    src --- application
    src --- infrastructure
    src --- domain
    application --- applicationBlocks
    infrastructure --- email
    infrastructure --- postgres
    domain --- domainBlocks
    tests --- unit
    tests --- integration
```

| Choice                                     | Why                                                                                                                                       | What it costs                                                         |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| Layers first, then blocks such as `auth`   | The layer decides what a file may import, so one Import Linter contract covers every block.                                               | A change to one block touches several folders.                        |
| `ports.py` next to `service.py`            | A service states what it needs without knowing Postgres or SMTP. Unit tests mock those Protocols.                                         | Each method is declared twice.                                        |
| `infrastructure/` is grouped by technology | Replacing SMTP changes `email/`, `config.py` and `dependencies.py`, but no service.                                                       | The code of one block is spread over technologies.                    |
| One `dependencies.py`                      | It is the only place that chooses concrete classes. Routes ask for a Protocol, and FastAPI passes the object.                             | `transport` imports it, so it depends on `infrastructure` indirectly. |
| A small `main.py`                          | It shows the whole app at a glance: its middleware, error handling and routers. The worker and the relay will get their own entry points. | Importing it reads the settings, so tests set them first.             |
| `db/` outside `src/`                       | dbmate applies the migrations, not the app. CI checks that they match `schema.sql`.                                                       | SQL lives in two places, migrations and repositories.                 |
| `unit/` and `integration/` are separate    | Unit tests run on every pull request without Docker. Integration tests need real services.                                                | Locks and constraints are not tested on pull requests.                |

### Client files

```mermaid
flowchart LR
    client["client/"]
    src["src/"]
    tests["tests/<br/>mirrors src"]

    start["main.tsx, router.tsx<br/>entry point, query and router setup"]
    routes["routes/<br/>one folder per URL"]
    features["features/"]
    integrations["integrations/api/<br/>api.ts, http-api.ts"]
    components["components/<br/>generic building blocks"]
    helpers["hooks/, lib/<br/>helpers without a subject"]

    login["login/"]
    app["_app/<br/>layout for logged-in users"]
    pages["index, projects/$projectId/,<br/>chats/$chatId/"]
    featureFolders["auth/, projects/<br/>components, hooks, store"]
    resources["auth/, projects/, chats/<br/>requests.ts, queries.ts"]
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

| Choice                                          | Why                                                                                                                              | What it costs                                               |
| ----------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| `features/` is grouped by subject               | Everything about logging in is in one folder. A feature never imports another feature, so each can change alone.                 | Code that two features need has to move to a shared folder. |
| `routes/` only loads data and composes features | TanStack Router turns the folders into URLs, so a page is found by its address.                                                  | Reading one page means opening its features too.            |
| All requests go through `integrations/`         | Components never call `fetch`. A cache key sits next to the request it belongs to.                                               | A new endpoint needs a request and often a query.           |
| Chats have an API folder but no feature         | API folders follow the resources of the backend. Features follow what the user does, and chats are managed as part of a project. | The two folder lists do not match.                          |
| `components/ui/` is separate from `components/` | shadcn files stay as they are shipped, so they are easy to update.                                                               | Two places to look for a component.                         |
| `-components/` next to a route                  | Layout that only one page uses stays with that page. The dash tells the router to skip the folder.                               | It has to move when a second page needs it.                 |

## One request: create a chat

Other requests to `/projects` and `/chats` take the same path. Each service call uses its own unit of work, which is one transaction.

```mermaid
sequenceDiagram
    actor user as User
    participant client as Client
    participant http as transport/http
    participant auth as AuthService
    participant projects as ProjectService
    participant db as Postgres

    user->>client: Click new chat
    client->>http: POST /projects/{id}/chats with session cookie
    http->>http: Check the origin
    http->>auth: find_user(token)
    auth->>db: Look up the session by token hash
    db-->>auth: User or nothing
    auth-->>http: User or None

    alt No valid session
        http-->>client: 401 login-required
        client->>user: Show the login page
    else Logged in
        http->>projects: create_chat(user_id, project_id, title)
        projects->>db: Insert the chat if the user owns the project
        alt No such project
            projects-->>http: ProjectNotFoundError
            http-->>client: 404 project-not-found
        else Chat inserted
            projects->>db: Commit
            projects-->>http: Chat
            http-->>client: 201 with the chat
            client->>client: Update the TanStack Query cache
            client->>user: Open the chat
        end
    end
```
