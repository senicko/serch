-- migrate:up

GRANT SELECT, INSERT, UPDATE, DELETE
    ON users, projects, chats, documents, messages, login_codes, sessions
    TO serch_app;

-- Applies to every table that later migrations create.
ALTER DEFAULT PRIVILEGES GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO serch_app;

-- migrate:down

ALTER DEFAULT PRIVILEGES REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM serch_app;

REVOKE SELECT, INSERT, UPDATE, DELETE
    ON users, projects, chats, documents, messages, login_codes, sessions
    FROM serch_app;
