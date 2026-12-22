# Research assistant

Research a collection of papers with swappable agent workflows. See [the architecture plan](docs/architecture.md).

## Setup

```bash
brew install dbmate
uv sync
docker compose up --detach --wait
./scripts/migrate.sh
```

Postgres listens on `127.0.0.1:5432` and Redis on `127.0.0.1:6380`.

## Database changes

Create a migration, edit the new file in `db/migrations`, then apply it:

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
