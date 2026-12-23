-- migrate:up

CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    email text NOT NULL CHECK (email = btrim(email) AND email <> ''),
    created_at timestamptz NOT NULL DEFAULT now()
);

-- "Ada@example.com" and "ada@example.com" are the same person.
CREATE UNIQUE INDEX users_email_key ON users (lower(email));

CREATE TABLE projects (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    -- No cascade: deleting a user must not silently erase their research.
    user_id uuid NOT NULL REFERENCES users (id),
    name text NOT NULL CHECK (btrim(name) <> ''),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX projects_user_id_created_at_id_idx ON projects (user_id, created_at DESC, id DESC);

CREATE TABLE chats (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    project_id uuid NOT NULL REFERENCES projects (id) ON DELETE CASCADE,
    title text NOT NULL DEFAULT 'New chat' CHECK (btrim(title) <> ''),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX chats_project_id_created_at_id_idx ON chats (project_id, created_at DESC, id DESC);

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

CREATE TABLE messages (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    chat_id uuid NOT NULL REFERENCES chats (id) ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('user', 'assistant')),
    content text NOT NULL CHECK (btrim(content) <> ''),
    citations jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(citations) = 'array'),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX messages_chat_id_created_at_id_idx ON messages (chat_id, created_at, id);

-- migrate:down

DROP TABLE messages;
DROP TABLE documents;
DROP TABLE chats;
DROP TABLE projects;
DROP TABLE users;
