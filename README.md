# serch

Research a collection of papers with swappable agent workflows.

- [How serch answers a question](docs/overview.md) explains the code. Start here.
- [The architecture plan](docs/architecture.md) covers the whole product and what is still to come.

## Run

Every command block starts from the repository root.

### Set up once

1. Install [Docker](https://docs.docker.com/get-docker/), [Node 24](https://nodejs.org) and the command line tools:

    ```bash
    brew install uv dbmate pnpm
    ```

2. Create the settings file:

    ```bash
    cp -n backend/.env.example backend/.env
    ```

3. Set `SECRET_KEY` and `OPENROUTER_API_KEY` in `backend/.env`. The comments in the file say how to create them. The other values work as they are.

4. Start Postgres, Redis, the file storage and the local mail server, then create the database tables:

    ```bash
    docker compose up --detach --wait
    ./backend/scripts/migrate.sh
    ```

5. Install the packages of the client. The backend installs its own when it starts.

    ```bash
    cd client && pnpm install
    ```

### Start

In a Rex terminal, one script starts everything in a new tab with five panes:

```bash
./scripts/dev.sh
```

Without Rex, start the services:

```bash
docker compose up --detach --wait
```

Then start these five processes, each in its own terminal. **All five must be running**, or questions are not answered and documents are not read.

1. The API saves questions and streams answers to the browser.

    ```bash
    cd backend && uv run fastapi dev
    ```

2. The relay moves jobs from Postgres to the queue in Redis.

    ```bash
    cd backend && uv run python -m serch.cmd.relay
    ```

3. The worker takes jobs from the queue and runs the agents. Each thread works on one question at a time.

    ```bash
    cd backend && uv run dramatiq serch.cmd.worker --processes 1 --threads 8
    ```

4. The ingestion worker reads uploaded documents, one at a time. It needs up to 4 GB of memory, and the first start downloads about 500 MB of models.

    ```bash
    cd backend && uv run dramatiq serch.cmd.ingestion_worker --processes 1 --threads 1
    ```

5. The client is the website.

    ```bash
    cd client && pnpm dev
    ```

Open <http://localhost:5173> and log in with any email address. The login code arrives in the local mail server, not in your real inbox.

| Address                      | Shows                    |
| ---------------------------- | ------------------------ |
| <http://localhost:5173>      | The app                  |
| <http://localhost:8025>      | Emails with login codes  |
| <http://localhost:8000/docs> | The reference of the API |

Every question costs money at [OpenRouter](https://openrouter.ai), usually well under a cent.

### After a change

- The API and the client reload changed code. The relay and the two workers do not, so restart them. In their panes, press `Ctrl+C` once, wait a few seconds, then press the up arrow and Return.
- After pulling, run `./backend/scripts/migrate.sh` from the repository root and `pnpm install` from `client/`.

### Stop

Press `Ctrl+C` once in each of the five terminals, then stop the services. Your data is kept.

```bash
docker compose stop
```

### When something does not work

| Problem                                  | What to do                                                                                                           |
| ---------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| A chat stays on "Starting"               | Start the relay and the worker. The question is saved, so you do not need to send it again.                          |
| A document stays on "Waiting to be read" | Start the relay and the ingestion worker.                                                                            |
| A worker does not stop                   | This happens if you press `Ctrl+C` twice. Close its terminal, or end it with `kill -9`. Its work is picked up again. |
| A document keeps going back to waiting   | The storage or OpenRouter is not available. Look at the ingestion worker, and check your credit.                     |
| No login code arrives                    | Look at <http://localhost:8025>. If the page does not open, start the services.                                      |
| A process reports a missing setting      | Compare `backend/.env` with `backend/.env.example`.                                                                  |
| A process cannot connect                 | Run `docker compose ps`. Every service must be healthy.                                                              |
| A table or column does not exist         | Run `./backend/scripts/migrate.sh`. If that does not help, [reset the database](#reset-the-database).                |

### Reset the database

This deletes all local data in Postgres and Redis, and all stored files. Stop the API, the relay and the workers first.

```bash
docker compose down --volumes
docker compose up --detach --wait
./backend/scripts/migrate.sh
```

Start them again and log in with a new code.

### Ask an agent from the terminal

This asks the `single` workflow about the documents of a project. It needs the services, but not the five processes. The project ID is in the address of the project's page.

```bash
cd backend && uv run scripts/ask.py <project ID> "What is a transformer?"
```

### Search documents from the terminal

This shows the five chunks that match a question best. It needs the services and at least one document that is "Searchable".

```bash
cd backend && uv run scripts/search.py <project ID> "What is a transformer?"
```
