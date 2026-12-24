-- migrate:up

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
