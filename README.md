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
   uv run fastapi dev
   ```

3. Client, from `client/`, in a second terminal:

   ```bash
   pnpm install
   pnpm dev
   ```

Open <http://localhost:5173>. Login codes arrive at <http://localhost:8025>.

The chat cannot answer questions yet, but the terminal can. Set `OPENROUTER_API_KEY` and `MODEL_CHAT` in `backend/.env`, as in `.env.example`. Then run this from `backend/`:

```bash
uv run scripts/ask.py "What is a transformer?"
```

## Tooling

Install [Docker](https://docs.docker.com/get-docker/) and [Node 24](https://nodejs.org), then:

```bash
brew install uv dbmate pnpm
```
