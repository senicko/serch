# Data model

This page lists what serch stores in Postgres, S3, LanceDB and Redis, and the rules that the stores enforce. [Architecture](architecture.md#stores) explains what each store is for.

## Postgres

[db/schema.sql](../backend/db/schema.sql) is the full structure, written by dbmate from [db/migrations/](../backend/db/migrations). SQL lives only in the repositories in [persistence/postgres/](../backend/src/serch/infrastructure/persistence/postgres).

```mermaid
erDiagram
    users ||--o{ sessions : has
    users ||--o{ projects : owns
    projects ||--o{ documents : contains
    projects ||--o{ chats : contains
    chats ||--o{ runs : contains
    chats ||--o{ messages : contains
    runs ||--|{ messages : "question and answer"
    runs ||--o{ runs : "graph_thread_id"
```

`login_codes`, `outbox_messages` and `document_deletions` have no foreign keys.

| Table                | One row is                              | Worth knowing                                                                        |
| -------------------- | --------------------------------------- | ------------------------------------------------------------------------------------ |
| `users`              | An account                              | The address is unique without regard to case                                         |
| `login_codes`        | A login code sent by email              | Holds an HMAC of the code. Deleted a day after it was created, with the next request |
| `sessions`           | A logged-in browser                     | The key is a hash of the token                                                       |
| `projects`           | A project                               | `user_id` is what every ownership check uses                                         |
| `chats`              | A chat                                  | `is_title_pending` is true until its [title](agents.md#chat-titles) is final         |
| `messages`           | A question or an answer                 | At most one of each per run. `citations` lists chunk IDs                             |
| `runs`               | The work on one question                | Its ID comes from the client. `events` holds the AG-UI events once it has ended      |
| `documents`          | A file and its ingestion status         | Unique by project and SHA-256                                                        |
| `document_deletions` | A deleted document with files or chunks | `delete_after` says when they are deleted                                            |
| `outbox_messages`    | A job for the queue                     | Deleted after delivery. A `NOTIFY` in the same transaction wakes the relay           |

The schema `langgraph` holds `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` and `checkpoint_migrations`. LangGraph defines their structure, and only LangGraph and the cleanup of [checkpoints](runs.md#checkpoints) use them.

### What Postgres enforces

- **One active run per chat.** The unique index `runs_active_chat_id_key` covers only `queued` and `running` runs.
- **A lease exists exactly while work is under way.** A `running` run and a `processing` document must have `lease_expires_at`, and no other may.
- **An error code exists exactly when something failed.**
- **`ended_at` is set exactly when a run has ended.**
- **Deleting a project or chat deletes everything in it,** except that a project with documents cannot be deleted.

IDs are `uuidv7()`, so they sort by time. The exception is the run ID, which the client chooses.

### Statuses

| Table       | Statuses                                                                | Never set today | Explained in                     |
| ----------- | ----------------------------------------------------------------------- | --------------- | -------------------------------- |
| `runs`      | `queued`, `running`, `completed`, `interrupted`, `cancelled`, `failed`  | `interrupted`   | [Runs](runs.md#status)           |
| `documents` | `uploading`, `queued`, `processing`, `searchable`, `complete`, `failed` | `complete`      | [Documents](documents.md#status) |

`attempt`, `lease_expires_at` and `enqueued_at` exist in both tables and work as described in [Lease and attempt](architecture.md#lease-and-attempt).

### Change the structure

1. Add a file to `db/migrations/`.
2. Run `./scripts/migrate.sh` from `backend/`.
3. Commit the migration together with the new `db/schema.sql`. CI fails if they differ.

## S3

| Key                           | Content                                                |
| ----------------------------- | ------------------------------------------------------ |
| `documents/<id>/original.pdf` | The uploaded file                                      |
| `documents/<id>/parsed.json`  | What Docling read, after cleaning                      |
| `documents/<id>/chunks.json`  | The chunks. A new attempt of the ingestion starts here |
| `lancedb/`                    | The files of LanceDB                                   |

The keys come from [application/documents/files.py](../backend/src/serch/application/documents/files.py). SeaweedFS stands in for S3 during development and in tests.

The bucket must accept `GET` and `PUT` from the origin of the client, with the header `x-amz-checksum-sha256`. [compose.yaml](../compose.yaml) sets this for SeaweedFS.

## LanceDB

There is one table per embedding model, whose name starts with `chunks-`. It holds the chunks of all projects. → `create_schema` in [lancedb/chunks.py](../backend/src/serch/infrastructure/persistence/lancedb/chunks.py)

| Column                                           | Content                                              |
| ------------------------------------------------ | ---------------------------------------------------- |
| `document_id`, `position`                        | Identify the chunk                                   |
| `headings`, `text`, `regions`, `is_bibliography` | The [chunk](documents.md#chunks)                     |
| `searchable_text`                                | Headings and text together, for the full-text search |
| `vector`                                         | The embedding of the same text                       |

The table does not know projects. A search first asks Postgres which documents it may look at.

## Redis

| Key                    | Content                                          | Lifetime                                                        |
| ---------------------- | ------------------------------------------------ | --------------------------------------------------------------- |
| `runs:<run ID>:events` | [Event log](runs.md#event-log) of a run          | One day after the last event, one hour after the end of the run |
| Keys of Dramatiq       | The queues `runs`, `chat-titles` and `ingestion` | Until the job is done                                           |

Redis must not evict keys. [compose.yaml](../compose.yaml) sets `noeviction` and turns on the append-only file.
