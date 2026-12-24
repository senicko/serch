-- migrate:up

-- Deleting a chat deletes its runs, and Postgres checks for each one that no other run refers to it.
CREATE INDEX runs_graph_thread_id_idx ON runs (graph_thread_id);

-- migrate:down

DROP INDEX runs_graph_thread_id_idx;
