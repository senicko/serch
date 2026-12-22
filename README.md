# Research assistant

Research a collection of papers with swappable agent workflows. See [the architecture plan](docs/architecture.md).

## Setup

```bash
brew install dbmate
docker compose up --detach --wait
cd backend
uv sync
./scripts/migrate.sh
cp .env.example .env  # then fill in SECRET_KEY
```

## Run

Run this and all the commands below from `backend/`.

```bash
uv run flask --app research.web:create run --port 8000 --debug
```

| Service                | Address                 |
| ---------------------- | ----------------------- |
| API                    | <http://127.0.0.1:8000> |
| Postgres               | `127.0.0.1:5432`        |
| Redis                  | `127.0.0.1:6380`        |
| Mailpit, sending email | `127.0.0.1:1025`        |
| Mailpit, reading email | <http://127.0.0.1:8025> |

## Database changes

Create a migration, edit the new file in `backend/db/migrations`, then apply it:

```bash
dbmate new add_something
./scripts/migrate.sh
```

Commit the migration together with the updated `db/schema.sql`. Never edit a migration that others have already applied; add a new one.

## Checks

```bash
uv run ruff format --check
uv run ruff check
uv run ty check
uv run pytest
```
