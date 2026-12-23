# serch: architecture diagrams

These diagrams show what is built today. The parts still to come, such as ingestion, agents and runs, are in [the architecture plan](architecture.md).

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
    entry["web.py<br/>entry point"]
    bootstrap["bootstrap.py<br/>builds the real classes and connects them"]
    config["config.py<br/>settings from the environment"]
    transport["transport/http<br/>validates input, picks status codes, sets cookies"]
    infrastructure["infrastructure<br/>Postgres and SMTP"]
    service["application/*/service.py<br/>rules, order of steps, when to commit"]
    ports["application/*/ports.py<br/>Protocols for services, repositories, units of work and email"]
    domain["domain<br/>models and errors"]

    entry --> bootstrap
    entry --> config
    bootstrap --> config
    bootstrap --> transport
    bootstrap --> infrastructure
    bootstrap --> service
    transport --> ports
    transport --> domain
    service --> ports
    service --> domain
    ports --> domain
    infrastructure --> domain
    service -.->|matches AuthService, ProjectService| ports
    infrastructure -.->|matches repositories, units of work, Mailer| ports
```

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
