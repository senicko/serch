-- migrate:up

-- No default: a document starts as an upload, and only its arrival queues it.
ALTER TABLE documents
    ALTER COLUMN status DROP DEFAULT,
    DROP CONSTRAINT documents_status_check,
    ADD CONSTRAINT documents_status_check CHECK (
        status IN ('uploading', 'queued', 'processing', 'searchable', 'complete', 'failed')
    );

-- Uploading the same file to a project again leads to the same document.
CREATE UNIQUE INDEX documents_project_id_sha256_key ON documents (project_id, sha256);

-- The sweeper looks for uploads that were never finished. Few exist at a time.
CREATE INDEX documents_uploading_created_at_idx ON documents (created_at)
    WHERE status = 'uploading';

-- Files whose document is gone. The relay deletes them from the file storage.
CREATE TABLE file_deletions (
    key text PRIMARY KEY,
    -- Later than the end of every upload to this key, or the file could come back.
    delete_after timestamptz NOT NULL
);

CREATE INDEX file_deletions_delete_after_idx ON file_deletions (delete_after);

-- migrate:down

DROP TABLE file_deletions;
DROP INDEX documents_uploading_created_at_idx;
DROP INDEX documents_project_id_sha256_key;
DELETE FROM documents WHERE status = 'uploading';
ALTER TABLE documents
    DROP CONSTRAINT documents_status_check,
    ADD CONSTRAINT documents_status_check CHECK (
        status IN ('queued', 'processing', 'searchable', 'complete', 'failed')
    ),
    ALTER COLUMN status SET DEFAULT 'queued';
