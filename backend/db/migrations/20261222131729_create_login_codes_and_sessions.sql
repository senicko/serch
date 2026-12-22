-- migrate:up

CREATE TABLE login_codes (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    email text NOT NULL,
    code_hash bytea NOT NULL,
    attempts integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    used_at timestamptz
);

CREATE INDEX login_codes_email_created_at_idx ON login_codes (email, created_at);

CREATE TABLE sessions (
    -- Only a hash is stored, so a leaked database does not contain usable sessions.
    token_hash bytea PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL
);

CREATE INDEX sessions_user_id_idx ON sessions (user_id);

-- migrate:down

DROP TABLE sessions;
DROP TABLE login_codes;
