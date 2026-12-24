-- migrate:up

-- The sweeper looks every few seconds for runs that are not progressing. Few runs are active, so
-- both indexes stay small.
CREATE INDEX runs_enqueued_at_idx ON runs (enqueued_at) WHERE status = 'queued';
CREATE INDEX runs_lease_expires_at_idx ON runs (lease_expires_at) WHERE status = 'running';

-- migrate:down

DROP INDEX runs_lease_expires_at_idx;
DROP INDEX runs_enqueued_at_idx;
