# Configuration

This page lists the settings, the limits in the code and the checks in CI. Settings come from environment variables or `backend/.env`. Limits are constants, and changing one is a code change.

## Settings

The classes are in [config.py](../backend/src/serch/config.py), and [.env.example](../backend/.env.example) holds values that fit the local services. A process does not start if one of its settings is missing or invalid.

| Class                 | Settings                                                                                | Needed by                  |
| --------------------- | --------------------------------------------------------------------------------------- | -------------------------- |
| `Settings`            | See the next table                                                                      | All four backend processes |
| `FileStorageSettings` | `S3_ENDPOINT_URL`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | All four backend processes |
| `KnowledgeSettings`   | `MODEL_EMBEDDING`                                                                       | Relay and both workers     |
| `ModelSettings`       | `OPENROUTER_API_KEY`, `MODEL_CHAT`, `MODEL_TITLE`                                       | Both workers               |

| Setting                               | Default | Meaning                                                             |
| ------------------------------------- | ------- | ------------------------------------------------------------------- |
| `DATABASE_URL`, `REDIS_URL`           | -       | Addresses of Postgres and Redis                                     |
| `SECRET_KEY`                          | -       | Key for the hashes of login codes, at least 32 characters           |
| `SMTP_HOST`, `SMTP_PORT`, `MAIL_FROM` | -       | Mail server. The connection has no encryption and no login          |
| `APP_ORIGIN`                          | -       | The only website that may use the API. HTTPS, or `http://localhost` |
| `IS_API_REFERENCE_ENABLED`            | `false` | Serves `/docs` and `/openapi.json` to anyone                        |
| `APP_DATABASE_POOL_SIZE`              | 10      | Postgres connections of an API process                              |
| `WORKER_DATABASE_POOL_SIZE`           | 10      | Postgres connections of a worker process                            |
| `WORKER_CHECKPOINT_POOL_SIZE`         | 4       | More connections of a worker process, for checkpoints               |
| `INGESTION_DATABASE_POOL_SIZE`        | 2       | Postgres connections of an ingestion worker process                 |
| `RELAY_DATABASE_POOL_SIZE`            | 3       | Postgres connections of a relay, which needs one more to listen     |

Leave `S3_ENDPOINT_URL` out to use AWS itself. `MODEL_CHAT` and `MODEL_TITLE` can be changed at any time. A new `MODEL_EMBEDDING` needs every document to be ingested again.

The client has one setting, `VITE_API_URL`, which is fixed when it is built. For development it is in [.env.development](../client/.env.development).

## Local addresses

| Service   | Address                                     |
| --------- | ------------------------------------------- |
| Client    | <http://localhost:5173>                     |
| API       | <http://localhost:8000>                     |
| Mailpit   | <http://localhost:8025>, SMTP on port 1025  |
| Postgres  | Port 5432                                   |
| Redis     | Port 6380                                   |
| SeaweedFS | Port 8333, buckets `serch` and `serch-test` |

## Time limits

| What                                          | Value                      | Constant                                                                                      | Code                                                                                                                                               |
| --------------------------------------------- | -------------------------- | --------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Lease of a run, and its renewal               | 30 seconds, every 3        | `RUN_LEASE`, `LEASE_RENEWAL_SECONDS`                                                          | [runs/service.py](../backend/src/serch/application/runs/service.py), [executor.py](../backend/src/serch/agents/executor.py)                        |
| One run                                       | 15 minutes                 | `RUN_TIME_LIMIT_SECONDS`                                                                      | [executor.py](../backend/src/serch/agents/executor.py)                                                                                             |
| Run or document without a job                 | 5 minutes                  | `JOB_PATIENCE`                                                                                | [runs/sweeper.py](../backend/src/serch/application/runs/sweeper.py), [ingestion/sweeper.py](../backend/src/serch/application/ingestion/sweeper.py) |
| Checkpoints after the last run                | 7 days                     | `CHECKPOINT_RETENTION`                                                                        | [runs/sweeper.py](../backend/src/serch/application/runs/sweeper.py)                                                                                |
| Event log after the last event, after the end | 1 day, 1 hour              | `ACTIVE_LIFETIME`, `ENDED_LIFETIME`                                                           | [event_log.py](../backend/src/serch/infrastructure/persistence/redis/event_log.py)                                                                 |
| Lease of a document, and its renewal          | 1 minute, every 10 seconds | `INGESTION_LEASE`, `LEASE_RENEWAL_SECONDS`                                                    | [ingestion/service.py](../backend/src/serch/application/ingestion/service.py)                                                                      |
| Parsing one document                          | 15 minutes                 | `PARSING_TIME_LIMIT`                                                                          | [docling.py](../backend/src/serch/infrastructure/parsing/docling.py)                                                                               |
| Upload link, download link                    | 15 minutes, 5 minutes      | `UPLOAD_LINK_LIFETIME`, `DOWNLOAD_LINK_LIFETIME`                                              | [files.py](../backend/src/serch/application/documents/files.py)                                                                                    |
| Unfinished upload                             | 1 day                      | `UPLOAD_PATIENCE`                                                                             | [documents/sweeper.py](../backend/src/serch/application/documents/sweeper.py)                                                                      |
| Files and chunks of a deleted document        | 75 minutes                 | `CONTENT_DELETION_DELAY`                                                                      | [files.py](../backend/src/serch/application/documents/files.py)                                                                                    |
| Login code, session                           | 10 minutes, 30 days        | `LOGIN_CODE_LIFETIME`, `SESSION_LIFETIME`                                                     | [auth/service.py](../backend/src/serch/application/auth/service.py)                                                                                |
| Claim of an outbox message                    | 30 seconds                 | `CLAIM_DURATION`                                                                              | [outbox/service.py](../backend/src/serch/application/outbox/service.py)                                                                            |
| Loops of the relay                            | 5 seconds to 1 hour        | `POLL_INTERVAL`, `SWEEP_INTERVAL`, `DOCUMENT_CLEANUP_INTERVAL`, `CHECKPOINT_CLEANUP_INTERVAL` | [relay.py](../backend/src/serch/cmd/relay.py)                                                                                                      |
| Silence of the chat model                     | 60 seconds                 | `MAX_SILENCE_MS`                                                                              | [openrouter.py](../backend/src/serch/infrastructure/llm/openrouter.py)                                                                             |
| Request for embeddings, and repeating it      | 30 seconds, 20 seconds     | `REQUEST_TIMEOUT`, `RETRY_DURATION`                                                           | [embeddings.py](../backend/src/serch/infrastructure/llm/embeddings.py)                                                                             |
| Connecting to S3, and one operation           | 5 seconds, 1 minute        | `CONNECT_TIMEOUT`, `OPERATION_TIMEOUT`                                                        | [s3.py](../backend/src/serch/infrastructure/storage/s3.py)                                                                                         |
| Any job, as a last resort                     | 1 hour                     | `JOB_TIME_LIMIT`                                                                              | [dramatiq.py](../backend/src/serch/infrastructure/queue/dramatiq.py)                                                                               |

## Count and size limits

| What                                          | Value            | Constant                                                  | Code                                                                                                                                               |
| --------------------------------------------- | ---------------- | --------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Attempts on a run or document                 | 3                | `MAX_ATTEMPTS`                                            | [runs/sweeper.py](../backend/src/serch/application/runs/sweeper.py), [ingestion/sweeper.py](../backend/src/serch/application/ingestion/sweeper.py) |
| Tool calls and model calls of one agent       | 30, 35           | `MAX_TOOL_CALLS`, `MAX_MODEL_CALLS`                       | [middleware.py](../backend/src/serch/agents/middleware.py)                                                                                         |
| Researchers for one question                  | 5                | `MAX_RESEARCHERS`                                         | [research.py](../backend/src/serch/agents/research.py)                                                                                             |
| Chunks from one search, from one reading      | 6, 8             | `FOUND_CHUNK_COUNT`, `READ_CHUNK_COUNT`                   | [tools/documents.py](../backend/src/serch/agents/tools/documents.py)                                                                               |
| Length of a chunk                             | 2,000 characters | `MAX_CHUNK_LENGTH`                                        | [docling_reader.py](../backend/src/serch/infrastructure/parsing/docling_reader.py)                                                                 |
| Chunks in one request for embeddings          | 32               | `BATCH_SIZE`                                              | [embeddings.py](../backend/src/serch/infrastructure/llm/embeddings.py)                                                                             |
| Size of a file                                | 50 MB            | `MAX_DOCUMENT_SIZE`                                       | [documents.py](../backend/src/serch/transport/http/documents.py)                                                                                   |
| Login codes per hour, attempts per login code | 5, 5             | `MAX_LOGIN_CODES_PER_HOUR`, `MAX_ATTEMPTS_PER_LOGIN_CODE` | [auth/service.py](../backend/src/serch/application/auth/service.py)                                                                                |
| Redis connections of a process                | 500              | `MAX_CONNECTIONS`                                         | [event_log.py](../backend/src/serch/infrastructure/persistence/redis/event_log.py)                                                                 |

`MAX_DOCUMENT_SIZE_BYTES` in [requests.ts](../client/src/integrations/api/projects/requests.ts) repeats the size limit in the client. Change both together.

## Checks in CI

[ci.yaml](../.github/workflows/ci.yaml) runs for every pull request and every push to `main`.

| Job                         | Checks                                                                                             |
| --------------------------- | -------------------------------------------------------------------------------------------------- |
| Backend format, lint, types | Ruff, ty and the layer rules of Import Linter                                                      |
| Backend unit tests          | `tests/unit`                                                                                       |
| Database                    | The migrations produce exactly `db/schema.sql`. After a push to `main`, also the integration tests |
| Client                      | Format, lint, types, tests and build                                                               |

[Tests](tests.md#kinds-of-tests) explains the kinds of tests.

## Running it in production

serch has not been deployed yet. [The roadmap](roadmap.md#before-the-first-deployment) lists what is missing. What is known already:

- Start the API with `uvicorn serch.cmd.server:app --timeout-graceful-shutdown 5`. Without the limit, it waits for every open stream before it stops.
- Client and API may have different origins, but must be on the same site, such as `app.example.com` and `api.example.com`. Otherwise the browser does not send the cookie.
- Watch the age of the oldest row in `outbox_messages`. If it grows, the relay or Redis is broken.
- Stop processes with `SIGTERM`. Workers then hand over what they are working on.
