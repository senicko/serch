Rules for `client/` are in `client/AGENTS.md`. Naming applies to the whole repo. The rest of this file covers `backend/`.

# Naming

- A name makes sense at the call site, without opening the file it comes from.
- Functions start with a verb and name their object: `getLoginCodeErrorMessage`, not `errorMessage`.
- Booleans read as a yes/no question: `isLoginCodeSent`, not `codeSent`.
- One term per concept. It is "login code", not "OTP" or "email code". Plain `code` is only for locals, parameters and fields whose context is already login.
- Do not repeat what the owner says: `SessionCookie.read`, not `SessionCookie.read_session_cookie`.
- API paths, JSON fields, problem types and database names are contracts. Do not rename them for style.

# Backend names

| Kind                        | Pattern                           | Example                   |
| --------------------------- | --------------------------------- | ------------------------- |
| Service Protocol            | `*Service`                        | `AuthService`             |
| Repository Protocol         | `*Repo`                           | `AuthRepo`                |
| Unit of work Protocol       | `*UnitOfWork`                     | `AuthUnitOfWork`          |
| Implementation              | Technology or strategy + Protocol | `PostgresAuthRepo`        |
| Domain exception            | `*Error`                          | `TooManyLoginCodesError`  |
| Request body                | `*Request`                        | `RequestLoginCodeRequest` |
| Service or repo variable    | Keeps the suffix                  | `auth_service`            |

# Layers

- `transport` → `application` → `domain`. `infrastructure` implements the Protocols in `application/*/ports.py`.
- `agents` sits beside `transport` and `infrastructure`, and imports only `application` and `domain`. It uses LangGraph directly: no Protocol around graphs, checkpointers or chat models. No other layer except `bootstrap` imports LangGraph.
- Every research graph takes `messages` and ends with the answer as its last message.
- Controllers call service Protocols only. SQL only in repositories. Repositories never commit.
- One unit of work per service, exposing only the repositories it needs.
- No email, HTTP, LLM, Redis or LanceDB calls inside a unit of work.
- Start background jobs only through the outbox, in the same transaction as the change. Only the relay uses `JobQueue`.
- Every job is safe to run twice. Its message holds IDs, never content or secrets.
- Document a method on its Protocol, not on the implementation.
- `uv run lint-imports` must pass.

# API errors

- RFC 9457 problem details. Controllers raise `Problem`, never `abort`.
- `type` is stable; do not rename it. `detail` tells the user what to do next.

# Python formatting

- Blank line before and after `with`, `if`, `for` and `try` blocks.
- Blank line before and after multi-line statements.
- Blank line before a final `return`.
- No blank line between an assignment and the `if` or `assert` that checks it.

# Python comments

- Docstrings only, written as reference documentation: behaviour, return value, raised exceptions.
- Start multiline docstrings on the line below the opening `"""`. Keep one-line docstrings on a single line.
- Leave a newline after `"""` comment of function bodies.
- No inline comments, narration or rationale.

# Tests

- `tests/unit`: no database, network, Docker or Docling. Runs on every pull request. Mock Protocols with `create_autospec(..., instance=True)`. Mirror the source: `src/serch/application/auth/service.py` → `tests/unit/application/auth/test_service.py`.
- `tests/integration`: real services and libraries; may be slow. Required for SQL, locks and constraints. Not run on pull requests, so run `uv run pytest` before committing backend changes.
- No test calls a paid model. Use fixed vectors and LangChain's fake chat models.
- One adapter per port. No in-memory or fallback adapters, for tests either.
- `tests/integration/support`: helpers. `conftest.py`: fixtures only, in the narrowest folder that needs them.
- Name tests after behaviour, not functions.
- No tests for configuration, schema definitions, libraries or code without decisions. Test a constraint through the service that relies on it.
