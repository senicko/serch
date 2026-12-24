# serch

Research a collection of papers with swappable agent workflows.

- [How serch answers a question](docs/overview.md) explains the code. Start here.
- [The architecture plan](docs/architecture.md) covers the whole product and what is still to come.

## Run

1. Services, from the repository root:

   ```bash
   docker compose up --detach --wait
   ```

2. API, from `backend/`. The first time, run `cp .env.example .env` and set `SECRET_KEY` and `OPENROUTER_API_KEY`.

   ```bash
   ./scripts/migrate.sh
   uv run fastapi dev
   ```

3. Relay, from `backend/`, in a second terminal. It moves jobs from Postgres to the queue.

   ```bash
   uv run python -m serch.relay
   ```

4. Worker, from `backend/`, in a third terminal. It runs the agents. Each thread works on one question at a time.

   ```bash
   uv run dramatiq serch.worker --processes 1 --threads 8
   ```

5. Client, from `client/`, in a fourth terminal:

   ```bash
   pnpm install
   pnpm dev
   ```

Open <http://localhost:5173>. Login codes arrive at <http://localhost:8025>.

Every question costs money at [OpenRouter](https://openrouter.ai), usually well under a cent. The worker does not reload changed code, so restart it after a change.

To ask one agent from the terminal, without the services, run this from `backend/`:

```bash
uv run scripts/ask.py "What is a transformer?"
```

## Reset the database

This deletes all local data in Postgres and Redis. Stop the API, the relay and the worker first, then run this from the repository root:

```bash
docker compose down --volumes
docker compose up --detach --wait
./backend/scripts/migrate.sh
```

Start the three again and log in with a new code.

## Tooling

Install [Docker](https://docs.docker.com/get-docker/) and [Node 24](https://nodejs.org), then:

```bash
brew install uv dbmate pnpm
```
