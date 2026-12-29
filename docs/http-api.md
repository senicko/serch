# HTTP API

The API is a FastAPI app that validates input, calls a service and formats the result. This page lists its routes, what it accepts and how it reports errors. The code is in [backend/src/serch/transport/http/](../backend/src/serch/transport/http).

During development, an interactive reference is at <http://localhost:8000/docs>. It is off unless `IS_API_REFERENCE_ENABLED` is true, and it does not show the shape of responses.

## Routes

Every route needs a login, except `POST /auth/codes`, `POST /auth/session`, `DELETE /auth/session` and `GET /health`. A unit test fails if a new route forgets it.

### Login, in [auth.py](../backend/src/serch/transport/http/auth.py)

| Route                  | Body               | Answer                                 |
| ---------------------- | ------------------ | -------------------------------------- |
| `POST /auth/codes`     | `email`            | `202 {login_id}`, and an email is sent |
| `POST /auth/session`   | `login_id`, `code` | `201 {user}` with the session cookie   |
| `GET /auth/session`    | -                  | `200 {user}`                           |
| `DELETE /auth/session` | -                  | `204`, the session is deleted          |

### Projects and chats, in [projects.py](../backend/src/serch/transport/http/projects.py)

| Route                          | Body    | Answer                                             |
| ------------------------------ | ------- | -------------------------------------------------- |
| `POST /projects`               | `name`  | `201 {project}`                                    |
| `GET /projects`                | -       | `200 {projects}`, newest first                     |
| `GET /projects/<id>`           | -       | `200 {project}`                                    |
| `PATCH /projects/<id>`         | `name`  | `200 {project}`                                    |
| `DELETE /projects/<id>`        | -       | `204`, or `409` while it contains documents        |
| `GET /projects/<id>/chats`     | -       | `200 {chats}`, newest first                        |
| `GET /projects/<id>/documents` | -       | `200 {documents}`, newest first, with their status |
| `GET /chats/<id>`              | -       | `200 {chat}`                                       |
| `PATCH /chats/<id>`            | `title` | `200 {chat}`                                       |
| `DELETE /chats/<id>`           | -       | `204`                                              |

### Documents, in [documents.py](../backend/src/serch/transport/http/documents.py)

| Route                           | Body                                | Answer                                                                  |
| ------------------------------- | ----------------------------------- | ----------------------------------------------------------------------- |
| `POST /projects/<id>/documents` | `file_name`, `size_bytes`, `sha256` | `200 {document, upload}`. `upload` is null if the file is already there |
| `POST /documents/<id>/complete` | -                                   | `202 {document}`, once the file has been sent                           |
| `GET /documents/<id>/file`      | -                                   | `200 {url}`, a link to the PDF for five minutes                         |
| `DELETE /documents/<id>`        | -                                   | `204`                                                                   |
| `GET /chunks/<id>`              | -                                   | `200 {chunk}`, the text behind a citation and its place on the pages    |

### Runs, in [runs.py](../backend/src/serch/transport/http/runs.py)

| Route                       | Body                 | Answer                                                         |
| --------------------------- | -------------------- | -------------------------------------------------------------- |
| `POST /projects/<id>/chats` | `run_id`, `question` | `201 {chat}`. Its run is followed with `GET /runs/<id>/events` |
| `GET /chats/<id>/runs`      | -                    | `200 {runs}`, oldest first, each with its messages             |
| `POST /chats/<id>/runs`     | `RunAgentInput`      | `200` and the events of the run over SSE                       |
| `GET /runs/<id>/events`     | -                    | `200` and all events of a run over SSE, live or old            |
| `POST /runs/<id>/cancel`    | -                    | `202`, the run ends a little later                             |

`GET /health` answers `200` if Postgres can be reached.

There is no pagination. Each list is wrapped in an object, so that a cursor can be added without breaking clients.

## Asking a question

The body of `POST /chats/<id>/runs` is AG-UI's `RunAgentInput`. A browser could change what it sends, so the server uses as little of it as possible.

| Field                                 | Use                                                                                                     |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `threadId`                            | Must equal the chat ID in the path                                                                      |
| `runId`                               | A UUID chosen by the client. The same ID again joins the existing run. An ID of another chat gets `409` |
| `messages`                            | Only the last one, which must be a text from the user. The history comes from Postgres                  |
| `forwardedProps`                      | Only `serch.workflow`, which must name a [workflow](agents.md#workflows)                                |
| `tools`, `state`, `context`, `resume` | Ignored                                                                                                 |

What the stream contains is described in [Agents](agents.md#ag-ui-events) and [Runs](runs.md#reading-a-run).

## Login and sessions

The first login with an address creates the account. There are no passwords.

| Rule                                                                                              | Protects against                              |
| ------------------------------------------------------------------------------------------------- | --------------------------------------------- |
| A login code has six digits, lasts 10 minutes and works once                                      | Reuse of an old code                          |
| It allows five attempts                                                                           | Guessing                                      |
| An address gets at most five login codes per hour                                                 | Guessing across many codes, flooding an inbox |
| Login codes and session tokens are stored only as hashes                                          | A leaked database                             |
| The cookie is `HttpOnly`, `SameSite=Lax` and, over HTTPS, `Secure` with the name `__Host-session` | Theft by scripts, requests from other sites   |
| Changes are refused if `Origin` names another website                                             | Cross-site request forgery                    |

A session lasts 30 days and is a row in Postgres, so logging out ends it immediately. Over `http://localhost` the cookie is called `session` and is not `Secure`, because Safari would refuse it.

Code: `AuthService` in [application/auth/service.py](../backend/src/serch/application/auth/service.py), [session_cookie.py](../backend/src/serch/transport/http/session_cookie.py), [cors.py](../backend/src/serch/transport/http/cors.py).

## Ownership

Every query for a user's data checks the owner through `projects.user_id`. The ID of another user's chat and an ID that does not exist give the same `404`, so nobody can find out which IDs exist.

## Input rules

| Input                    | Rule                            |
| ------------------------ | ------------------------------- |
| Project name, chat title | 1 to 200 characters             |
| Question                 | 1 to 20,000 characters          |
| File name                | 1 to 255 characters             |
| File size                | 1 to 50,000,000 bytes           |
| All of these texts       | Trimmed, without NUL characters |

## Errors

Errors are problem details as in [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html), with the content type `application/problem+json`. Clients decide by `type`, never by the text.

```json
{
  "type": "/problems/invalid-code",
  "title": "The login code is not valid",
  "status": 401,
  "detail": "The code is wrong, has expired or was already used. Request a new one."
}
```

| `type`                               | Status | When                                                              |
| ------------------------------------ | ------ | ----------------------------------------------------------------- |
| `/problems/login-required`           | 401    | There is no valid session                                         |
| `/problems/invalid-code`             | 401    | The login code is wrong, expired or used                          |
| `/problems/too-many-codes`           | 429    | An address asked for too many login codes                         |
| `/problems/origin-not-allowed`       | 403    | Another website asked for a change                                |
| `/problems/invalid-request`          | 422    | The input is invalid. `errors` lists a JSON Pointer to each value |
| `/problems/project-not-found`        | 404    | -                                                                 |
| `/problems/project-has-documents`    | 409    | A project with documents cannot be deleted                        |
| `/problems/chat-not-found`           | 404    | -                                                                 |
| `/problems/document-not-found`       | 404    | -                                                                 |
| `/problems/document-not-uploaded`    | 409    | The upload was completed, but the file is not in S3               |
| `/problems/invalid-document`         | 422    | The uploaded file is not a PDF or does not have the promised size |
| `/problems/chunk-not-found`          | 404    | -                                                                 |
| `/problems/file-storage-unavailable` | 503    | S3 does not answer                                                |
| `/problems/run-not-found`            | 404    | -                                                                 |
| `/problems/chat-has-active-run`      | 409    | The chat is still answering another question                      |
| `/problems/run-id-taken`             | 409    | The run ID belongs to another chat                                |

Other HTTP errors have the type `about:blank`. Once a stream has started, its status is already `200`, so a failure arrives as a `RUN_ERROR` event with an [`error_code`](runs.md#status).

The routers for projects, documents and runs turn the exceptions of the domain into problems in one dependency, such as `report_run_errors`. `Problem` and the handlers for all other errors are in [problems.py](../backend/src/serch/transport/http/problems.py).

## Add a route

1. Add the rule to a service, and its SQL to a repository.
2. Add the controller to the router of its subject. Take the user from `CurrentUserDep` and the service from its `*Dep` alias in [dependencies.py](../backend/src/serch/dependencies.py).
3. Turn new domain errors into a `Problem` with a new, stable type.
4. Add the function to `requests.ts` of the matching folder in [client/src/integrations/api/](../client/src/integrations/api).
