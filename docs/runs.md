# Runs

A run is the work on one question, seen as one stream of events from start to end. This page follows a run through the system and explains how it survives crashes, reloads and cancelling. What the agents do inside a run is in [Agents](agents.md).

## Code

Start with `executor.py`. Everything else either calls it or is called by it.

| Part                                      | Code                                                                                                                                                                             |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Routes                                    | [transport/http/runs.py](../backend/src/serch/transport/http/runs.py)                                                                                                            |
| Starting, claiming, cancelling and ending | `RunService` in [application/runs/service.py](../backend/src/serch/application/runs/service.py)                                                                                  |
| Work on one run                           | `LangGraphRunExecutor` in [agents/executor.py](../backend/src/serch/agents/executor.py)                                                                                          |
| Publishing events and remembering them    | `RunEventWriter` in [agents/run_event_writer.py](../backend/src/serch/agents/run_event_writer.py)                                                                                |
| Event log                                 | `RedisEventLog` in [redis/event_log.py](../backend/src/serch/infrastructure/persistence/redis/event_log.py)                                                                      |
| Stream for a reader                       | `RunStreamService` in [application/runs/streaming.py](../backend/src/serch/application/runs/streaming.py)                                                                        |
| First and last events, conversion to JSON | [application/runs/events.py](../backend/src/serch/application/runs/events.py)                                                                                                    |
| Closing what a crash left open            | `OpenItems` in [application/runs/open_items.py](../backend/src/serch/application/runs/open_items.py)                                                                             |
| Rescue of stuck runs                      | `RunSweeperService` in [application/runs/sweeper.py](../backend/src/serch/application/runs/sweeper.py)                                                                           |
| SQL                                       | [postgres/runs.py](../backend/src/serch/infrastructure/persistence/postgres/runs.py), [postgres/sweeper.py](../backend/src/serch/infrastructure/persistence/postgres/sweeper.py) |
| Connection in the browser                 | [run-agent.ts](../client/src/integrations/agent/run-agent.ts)                                                                                                                    |

## From question to answer

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant P as Postgres
    participant R as Redis
    participant W as Worker
    B->>A: POST /chats/{id}/runs with a run ID
    A->>P: Save message, queued run and outbox message
    A->>R: Follow the event log
    P-->>R: The relay adds the job
    R->>W: Run job
    W->>P: Claim the run
    loop Until the graph ends
        W->>P: Save a checkpoint after each step
        W->>R: Append events
        R-->>A: New events
        A-->>B: Events over SSE
    end
    W->>P: Save answer, events and status completed
    W->>R: Append RUN_FINISHED
    R-->>A: RUN_FINISHED
    A-->>B: RUN_FINISHED
```

1. **The browser chooses the run ID.** If the request is repeated, the same ID leads to the same run. → `RunAgent.start`
2. **The API saves the question** with the run and its job in one transaction. The response stays open and forwards events. → `RunService.start_run`
3. **The relay delivers the job**, as described in [Outbox](architecture.md#outbox).
4. **A worker claims the run.** Two tasks then run side by side, one for the graph and one that renews the lease. → `execute_run`, `_answer_question`
5. **The graph works.** If the graph thread has a checkpoint, it continues from there. Otherwise it gets the messages of the chat. → `_stream_graph`
6. **Each part of its output becomes AG-UI events**, which are appended to the event log. → `AgUiMapper.map_part`, `RunEventWriter.write`
7. **The worker saves the answer**, its citations, all events and the status in one transaction. Only then does it publish the last event. → `RunService.complete_run`

### The first question of a chat

There is no empty chat. `POST /projects/<id>/chats` saves the chat, the message, the run, a `RunJob` and a `ChatTitleJob` in one transaction, and returns the chat instead of a stream. The client opens the chat and follows its run like after a reload. → `RunService.start_chat`

### Earlier messages

The history comes from the `messages` table, never from the browser or from earlier checkpoints. An earlier question without an answer gets a note that it was not answered, so that the model does not answer it together with the new one. → `build_history` in [history.py](../backend/src/serch/agents/history.py)

## Status

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: a worker claims it
    running --> queued: the worker died or handed it over
    queued --> cancelled: the user cancels
    running --> completed
    running --> cancelled: the user cancels
    running --> failed
    completed --> [*]
    cancelled --> [*]
    failed --> [*]
```

- An ended run never changes again.
- A chat has at most one `queued` or `running` run. A partial unique index enforces it, and a second question gets `409`.
- The status `interrupted` exists in the schema and the types, but nothing sets it yet.

A failed run has one of these codes, which clients may rely on:

| `error_code`           | Meaning                                                                | Set by      |
| ---------------------- | ---------------------------------------------------------------------- | ----------- |
| `run-failed`           | Any other error, such as a model that keeps failing or an empty answer | Worker      |
| `run-timed-out`        | The run took longer than 15 minutes                                    | Worker      |
| `workflow-unavailable` | The workflow or its version no longer exists                           | Worker      |
| `too-many-attempts`    | The third worker died while working on it                              | Run sweeper |

## Three IDs

| ID              | In AG-UI   | In LangGraph | Lives for                           |
| --------------- | ---------- | ------------ | ----------------------------------- |
| Chat ID         | `threadId` | -            | The whole chat                      |
| Run ID          | `runId`    | -            | One stream                          |
| Graph thread ID | -          | `thread_id`  | One question, over one or more runs |

Today every run starts a graph thread of its own, so its `graph_thread_id` equals its ID. They differ once a run can be continued by a new one, which is [planned](roadmap.md#continuing-runs-and-interrupts).

## Checkpoints

LangGraph saves the state of a graph in Postgres after each step. A worker that takes over a run continues from the last checkpoint, and finished researchers do not run again.

- The graph is streamed with `durability="sync"`, so each step is saved before the next one starts. Stopping a run in the middle is therefore safe.
- An unfinished step runs again from its beginning, including its model call.
- dbmate owns the tables. The app never calls LangGraph's `setup()`. An integration test compares our tables with those of the installed package.
- Checkpoints are deleted seven days after the last run of their graph thread ended, or once the chat is deleted.

Code: [postgres/checkpoints.py](../backend/src/serch/infrastructure/persistence/postgres/checkpoints.py), `PostgresCheckpointRepo` in [postgres/sweeper.py](../backend/src/serch/infrastructure/persistence/postgres/sweeper.py).

## Event log

Each run has a Redis Stream with the key `runs:<run ID>:events`. An entry holds a list of events as JSON.

- **Entry IDs begin with the attempt**, such as `2-0`. Redis refuses IDs that are not larger than the last one, so a worker that lost the run cannot append any more.
- **An append never creates the log.** If Redis loses a log in the middle of a run, it does not start again without its beginning. The worker keeps all events in memory and saves them with the answer.
- The log is kept for a day after the last event, and for an hour after the run has ended.

### Reading a run

`POST /chats/<id>/runs` and `GET /runs/<id>/events` use the same code. A reader always gets every event from the first one, and exactly one last event.

| Situation                                               | Where the events come from                                                      |
| ------------------------------------------------------- | ------------------------------------------------------------------------------- |
| The run has ended                                       | `runs.events` in Postgres                                                       |
| The run is active                                       | Redis, from the first event, then live                                          |
| The run ended, but its last event is not in the log     | Redis, then the API closes what is open and builds the last event from Postgres |
| The run ended without a worker, so no events were saved | The API builds `RUN_STARTED` and the last event                                 |
| The chat was deleted                                    | The API ends the stream with `RUN_ERROR`                                        |

The API checks Postgres only when two seconds pass without a new event. It holds no database connection while it waits.

In stored events, the many small pieces of one text are joined into one. → `merge_deltas` in [ag_ui/events.py](../backend/src/serch/agents/ag_ui/events.py)

### After a lost worker

The next worker repairs the log before it continues. → `RunEventWriter.open`

1. It reads the events of earlier attempts.
2. It closes every open message, tool call and researcher.
3. It marks the closed messages and tool calls with `serch.discarded`. The client then removes them, because the next attempt writes them again.
4. It goes on without a second `RUN_STARTED`.

## Cancelling

`POST /runs/<id>/cancel` answers `202` at once.

- A `queued` run becomes `cancelled` immediately.
- For a `running` run, the request is noted in `cancel_requested_at`. The worker sees it when it renews its lease, within about three seconds. It then cancels the task that streams the graph, even during a model call.
- The events so far are saved, so the partial answer stays visible. If the worker is dead, the sweeper cancels the run without events.

## When something fails

| What happens                      | What the user sees                           | Why it works                                                                     |
| --------------------------------- | -------------------------------------------- | -------------------------------------------------------------------------------- |
| The page is reloaded              | The same answer, still growing               | The event log is read again from the start                                       |
| The API restarts                  | A short pause                                | The run belongs to the worker, and the page connects again                       |
| A worker is stopped               | A pause of a few seconds                     | It puts the run back to `queued` with a new job before it exits. → `release_run` |
| A worker is killed                | A pause of about 35 seconds                  | The lease expires, and the sweeper queues the run again                          |
| Three workers die on the same run | An error message                             | The sweeper gives up, so that one question cannot occupy the workers forever     |
| The relay or Redis is down        | The question waits                           | The outbox message stays in Postgres                                             |
| Redis fails during an answer      | A pause of about 35 seconds after it is back | The worker lets go of the run without failing it                                 |
| A job gets lost in Redis          | A pause of about five minutes                | A run that stays `queued` this long gets a new job                               |
| A frozen worker wakes up too late | Nothing                                      | Postgres and Redis refuse changes from an older attempt                          |
| The answer cannot be saved        | An error message or another attempt          | The answer and the status are saved together or not at all                       |

Every claim counts as an attempt, also when the worker before it was stopped on purpose. Only a run whose lease has expired can fail with `too-many-attempts`.

## Limits

- **A cancelled or failed run cannot be continued.** The user asks again instead.
- **A crash can repeat a step.** If a worker dies between finishing a step and saving it, the text of that step appears twice in the steps or is marked as discarded. The answer is not affected.
- **Long chats are sent to the model in full.** Nothing shortens the history.
- **`runs.events` grows with every answer,** and nothing deletes it before the chat is deleted.
