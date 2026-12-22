# Research assistant

Research a collection of papers with swappable agent workflows. See [the architecture plan](docs/architecture.md).

## Setup

```bash
uv sync
docker compose up --detach --wait
```

Postgres listens on `127.0.0.1:5432` and Redis on `127.0.0.1:6380`.

## Checks

```bash
uv run ruff format --check
uv run ruff check
uv run ty check
uv run pytest
```
