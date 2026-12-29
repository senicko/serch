-- migrate:up

-- A parsed document has its chunks in the file storage, but they cannot be searched yet.
ALTER TABLE documents
    DROP CONSTRAINT documents_status_check,
    ADD CONSTRAINT documents_status_check CHECK (
        status IN (
            'uploading', 'queued', 'processing', 'parsed', 'searchable', 'complete', 'failed'
        )
    ),
    -- How many workers have claimed the document. Only the latest one may save its result.
    ADD COLUMN attempt integer NOT NULL DEFAULT 0,
    -- When another worker may take over the document.
    ADD COLUMN lease_expires_at timestamptz,
    -- When the job of the document was last written to the outbox.
    ADD COLUMN enqueued_at timestamptz NOT NULL DEFAULT now(),
    ADD COLUMN error_code text,
    ADD CONSTRAINT documents_lease_check
        CHECK ((status = 'processing') = (lease_expires_at IS NOT NULL)),
    ADD CONSTRAINT documents_error_code_check
        CHECK ((status = 'failed') = (error_code IS NOT NULL));

-- The sweeper looks every few seconds for documents that are not progressing. Few are, so both
-- indexes stay small.
CREATE INDEX documents_enqueued_at_idx ON documents (enqueued_at) WHERE status = 'queued';
CREATE INDEX documents_lease_expires_at_idx ON documents (lease_expires_at)
    WHERE status = 'processing';

-- migrate:down

DROP INDEX documents_lease_expires_at_idx;
DROP INDEX documents_enqueued_at_idx;
ALTER TABLE documents
    DROP CONSTRAINT documents_error_code_check,
    DROP CONSTRAINT documents_lease_check,
    DROP COLUMN error_code,
    DROP COLUMN enqueued_at,
    DROP COLUMN lease_expires_at,
    DROP COLUMN attempt;
UPDATE documents SET status = 'queued' WHERE status = 'parsed';
ALTER TABLE documents
    DROP CONSTRAINT documents_status_check,
    ADD CONSTRAINT documents_status_check CHECK (
        status IN ('uploading', 'queued', 'processing', 'searchable', 'complete', 'failed')
    );
