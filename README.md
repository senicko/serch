# serch

Research a collection of papers with swappable agent workflows. See [the architecture plan](docs/architecture.md).

## Setup

```bash
brew install dbmate
docker compose up --detach --wait
cd backend
uv sync
./scripts/migrate.sh
cp .env.example .env  # then fill in SECRET_KEY
cd ../client
pnpm install
```

## Run

Start the API from `backend/`:

```bash
uv run flask --app serch.web:create run --port 8000 --debug
```

Start the client from `client/`, in a second terminal:

```bash
pnpm dev
```

Then open <https://app.serch.localtest.me:8443>. Login codes arrive in Mailpit.

| Service                | Address                 |
| ---------------------- | ----------------------- |
| App                    | <https://app.serch.localtest.me:8443> |
| API                    | <https://api.serch.localtest.me:8443> |
| Postgres               | `127.0.0.1:5432`        |
| Redis                  | `127.0.0.1:6380`        |
| Mailpit, sending email | `127.0.0.1:1025`        |
| Mailpit, reading email | <http://127.0.0.1:8025> |

## Local HTTPS

`localtest.me` is a public domain whose subdomains all point to `127.0.0.1`, so the local setup behaves like a real one. The more obvious `.localhost` does not work: Safari and other WebKit browsers treat `app.` and `api.` as unrelated sites there and drop the session cookie.

Looking the name up needs an internet connection. To work offline, add this line to `/etc/hosts`:

```text
127.0.0.1 app.serch.localtest.me api.serch.localtest.me
```

Caddy creates its own certificate authority. Trust it once, from the repository root, to avoid browser warnings:

```bash
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt caddy/root.crt
```

```bash
security add-trusted-cert -r trustRoot -k ~/Library/Keychains/login.keychain-db caddy/root.crt
```

Anyone who has this authority's private key could impersonate websites to your computer. The key stays in the `serch_caddy-data` Docker volume. To undo the trust:

```bash
security remove-trusted-cert caddy/root.crt
```

## Database changes

Run these from `backend/`.

Create a migration, edit the new file in `backend/db/migrations`, then apply it:

```bash
dbmate new add_something
./scripts/migrate.sh
```

Commit the migration together with the updated `db/schema.sql`. Never edit a migration that others have already applied; add a new one.

## Checks

Backend, from `backend/`:

```bash
uv run ruff format --check
uv run ruff check
uv run ty check
uv run lint-imports
uv run pytest
```

The unit tests need no Docker services:

```bash
uv run pytest tests/unit
```

Client, from `client/`:

```bash
pnpm format:check
pnpm lint
pnpm test
pnpm build
```
