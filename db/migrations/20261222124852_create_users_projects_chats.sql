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

CREATE INDEX projects_user_id_created_at_idx ON projects (user_id, created_at DESC);

CREATE TABLE chats (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    project_id uuid NOT NULL REFERENCES projects (id) ON DELETE CASCADE,
    title text NOT NULL DEFAULT 'New chat' CHECK (btrim(title) <> ''),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX chats_project_id_created_at_idx ON chats (project_id, created_at DESC);

-- migrate:down

DROP TABLE chats;
DROP TABLE projects;
DROP TABLE users;
