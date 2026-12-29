-- migrate:up

-- The chunks of a document are now embedded in the same job, so no document stays parsed. Those
-- that are get a new job from the sweeper, which uses their saved chunks.
UPDATE documents SET status = 'queued', enqueued_at = '-infinity' WHERE status = 'parsed';
ALTER TABLE documents
    DROP CONSTRAINT documents_status_check,
    ADD CONSTRAINT documents_status_check CHECK (
        status IN ('uploading', 'queued', 'processing', 'searchable', 'complete', 'failed')
    );

-- Deleted documents whose files and chunks still exist. The relay deletes them.
CREATE TABLE document_deletions (
    -- No foreign key, because the document is gone.
    document_id uuid PRIMARY KEY,
    -- Later than the end of every upload and job of the document, or they could bring it back.
    delete_after timestamptz NOT NULL
);

CREATE INDEX document_deletions_delete_after_idx ON document_deletions (delete_after);

INSERT INTO document_deletions (document_id, delete_after)
SELECT split_part(key, '/', 2)::uuid, max(delete_after) FROM file_deletions GROUP BY 1;

DROP TABLE file_deletions;

-- migrate:down

CREATE TABLE file_deletions (
    key text PRIMARY KEY,
    delete_after timestamptz NOT NULL
);

CREATE INDEX file_deletions_delete_after_idx ON file_deletions (delete_after);

INSERT INTO file_deletions (key, delete_after)
SELECT 'documents/' || document_id || '/' || name, delete_after FROM document_deletions
CROSS JOIN unnest(ARRAY['original.pdf', 'parsed.json', 'chunks.json']) AS name;

DROP TABLE document_deletions;

ALTER TABLE documents
    DROP CONSTRAINT documents_status_check,
    ADD CONSTRAINT documents_status_check CHECK (
        status IN (
            'uploading', 'queued', 'processing', 'parsed', 'searchable', 'complete', 'failed'
        )
    );
