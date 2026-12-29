-- migrate:up

-- A chat now starts with a question, whose beginning is its title until a model has written one.
ALTER TABLE chats
    ALTER COLUMN title DROP DEFAULT,
    ADD COLUMN is_title_pending boolean NOT NULL DEFAULT false;

-- migrate:down

DELETE FROM outbox_messages WHERE job_name = 'chat-title';

ALTER TABLE chats
    ALTER COLUMN title SET DEFAULT 'New chat',
    DROP COLUMN is_title_pending;
