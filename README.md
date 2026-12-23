# serch

Research a collection of papers with swappable agent workflows. See [the architecture plan](docs/architecture.md).

## Run

1. Services, from the repository root:

   ```bash
   docker compose up --detach --wait
   ```

2. API, from `backend/`. The first time, run `cp .env.example .env` and set `SECRET_KEY`.

   ```bash
   ./scripts/migrate.sh
   uv run uvicorn serch.web:create --factory --port 8000 --reload --reload-dir src
   ```

3. Client, from `client/`, in a second terminal:

   ```bash
   pnpm install
   pnpm dev
   ```

Open <http://localhost:5173>. Login codes arrive at <http://localhost:8025>.

## Tooling

Install [Docker](https://docs.docker.com/get-docker/) and [Node 24](https://nodejs.org), then:

```bash
brew install uv dbmate pnpm
```
