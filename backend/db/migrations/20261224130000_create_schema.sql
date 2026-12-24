-- migrate:up

CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    email text NOT NULL CHECK (email = btrim(email) AND email <> ''),
    created_at timestamptz NOT NULL DEFAULT now()
);

-- "Ada@example.com" and "ada@example.com" are the same person.
CREATE UNIQUE INDEX users_email_key ON users (lower(email));

CREATE TABLE login_codes (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    email text NOT NULL,
    code_hash bytea NOT NULL,
    attempts integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    used_at timestamptz
);

CREATE INDEX login_codes_email_created_at_idx ON login_codes (email, created_at);

CREATE TABLE sessions (
    -- Only a hash is stored, so a leaked database does not contain usable sessions.
    token_hash bytea PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL
);

CREATE INDEX sessions_user_id_idx ON sessions (user_id);

CREATE TABLE projects (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    -- No cascade: deleting a user must not silently erase their research.
    user_id uuid NOT NULL REFERENCES users (id),
    name text NOT NULL CHECK (btrim(name) <> ''),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX projects_user_id_created_at_id_idx ON projects (user_id, created_at DESC, id DESC);

CREATE TABLE documents (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    -- No cascade: the file and the LanceDB chunks of a document must be deleted with it.
    project_id uuid NOT NULL REFERENCES projects (id),
    file_name text NOT NULL CHECK (btrim(file_name) <> ''),
    size_bytes bigint NOT NULL CHECK (size_bytes > 0),
    sha256 bytea NOT NULL CHECK (octet_length(sha256) = 32),
    status text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'processing', 'searchable', 'complete', 'failed')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX documents_project_id_created_at_id_idx
    ON documents (project_id, created_at DESC, id DESC);

CREATE TABLE chats (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    project_id uuid NOT NULL REFERENCES projects (id) ON DELETE CASCADE,
    title text NOT NULL DEFAULT 'New chat' CHECK (btrim(title) <> ''),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX chats_project_id_created_at_id_idx ON chats (project_id, created_at DESC, id DESC);

CREATE TABLE runs (
    -- No default: the client creates the ID, so sending a question twice starts one run.
    id uuid PRIMARY KEY,
    chat_id uuid NOT NULL REFERENCES chats (id) ON DELETE CASCADE,
    -- The run that asked the question. A run that continues another one keeps its value.
    graph_thread_id uuid NOT NULL REFERENCES runs (id),
    workflow text NOT NULL,
    workflow_version integer NOT NULL,
    status text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'running', 'completed', 'interrupted', 'cancelled', 'failed')),
    -- How many workers have claimed the run. Only the latest one may save its result.
    attempt integer NOT NULL DEFAULT 0,
    -- When another worker may take over the run.
    lease_expires_at timestamptz,
    cancel_requested_at timestamptz,
    -- When the job of the run was last written to the outbox.
    enqueued_at timestamptz NOT NULL DEFAULT now(),
    error_code text,
    -- AG-UI events of a run that has ended.
    events jsonb CHECK (jsonb_typeof(events) = 'array'),
    created_at timestamptz NOT NULL DEFAULT now(),
    ended_at timestamptz,
    CONSTRAINT runs_lease_check CHECK ((status = 'running') = (lease_expires_at IS NOT NULL)),
    CONSTRAINT runs_ended_at_check
        CHECK ((status IN ('queued', 'running')) = (ended_at IS NULL)),
    CONSTRAINT runs_error_code_check CHECK ((status = 'failed') = (error_code IS NOT NULL))
);

-- A chat has at most one active run.
CREATE UNIQUE INDEX runs_active_chat_id_key ON runs (chat_id)
    WHERE status IN ('queued', 'running');

CREATE INDEX runs_chat_id_created_at_id_idx ON runs (chat_id, created_at DESC, id DESC);

-- Deleting a chat deletes its runs, and Postgres checks for each one that no other run refers to it.
CREATE INDEX runs_graph_thread_id_idx ON runs (graph_thread_id);

-- The sweeper looks every few seconds for runs that are not progressing. Few runs are active, so
-- both indexes stay small.
CREATE INDEX runs_enqueued_at_idx ON runs (enqueued_at) WHERE status = 'queued';
CREATE INDEX runs_lease_expires_at_idx ON runs (lease_expires_at) WHERE status = 'running';

CREATE TABLE messages (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    chat_id uuid NOT NULL REFERENCES chats (id) ON DELETE CASCADE,
    run_id uuid NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('user', 'assistant')),
    content text NOT NULL CHECK (btrim(content) <> ''),
    citations jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(citations) = 'array'),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX messages_chat_id_created_at_id_idx ON messages (chat_id, created_at, id);

-- A job that runs twice cannot save a second answer.
CREATE UNIQUE INDEX messages_run_id_role_key ON messages (run_id, role);

CREATE TABLE outbox_messages (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    job_name text NOT NULL,
    -- Only IDs, never content or secrets.
    payload jsonb NOT NULL,
    -- Until when one relay may deliver the message.
    claimed_until timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX outbox_messages_created_at_id_idx ON outbox_messages (created_at, id);

-- The tables that setup() of langgraph-checkpoint-postgres 3.3.0 creates. An integration test
-- compares the two, so that an upgrade of the package cannot change them unnoticed.
CREATE SCHEMA langgraph;

CREATE TABLE langgraph.checkpoint_migrations (
    v integer PRIMARY KEY
);

CREATE TABLE langgraph.checkpoints (
    thread_id text NOT NULL,
    checkpoint_ns text NOT NULL DEFAULT '',
    checkpoint_id text NOT NULL,
    parent_checkpoint_id text,
    type text,
    checkpoint jsonb NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}',
    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)
);

CREATE INDEX checkpoints_thread_id_idx ON langgraph.checkpoints (thread_id);

CREATE TABLE langgraph.checkpoint_blobs (
    thread_id text NOT NULL,
    checkpoint_ns text NOT NULL DEFAULT '',
    channel text NOT NULL,
    version text NOT NULL,
    type text NOT NULL,
    blob bytea,
    PRIMARY KEY (thread_id, checkpoint_ns, channel, version)
);

CREATE INDEX checkpoint_blobs_thread_id_idx ON langgraph.checkpoint_blobs (thread_id);

CREATE TABLE langgraph.checkpoint_writes (
    thread_id text NOT NULL,
    checkpoint_ns text NOT NULL DEFAULT '',
    checkpoint_id text NOT NULL,
    task_id text NOT NULL,
    idx integer NOT NULL,
    channel text NOT NULL,
    type text,
    blob bytea NOT NULL,
    task_path text NOT NULL DEFAULT '',
    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
);

CREATE INDEX checkpoint_writes_thread_id_idx ON langgraph.checkpoint_writes (thread_id);

-- The migrations of the package that these tables already contain.
INSERT INTO langgraph.checkpoint_migrations (v) SELECT generate_series(0, 9);

-- migrate:down

DROP SCHEMA langgraph CASCADE;
DROP TABLE outbox_messages;
DROP TABLE messages;
DROP TABLE runs;
DROP TABLE chats;
DROP TABLE documents;
DROP TABLE projects;
DROP TABLE sessions;
DROP TABLE login_codes;
DROP TABLE users;
