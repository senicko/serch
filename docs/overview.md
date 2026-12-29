# How serch answers a question

This is the guide to the code that exists. It follows one question through the system, then explains the choices behind it. [The architecture plan](architecture.md) covers the whole product, including what is not built yet. `AGENTS.md` defines the terms.

## The idea

A question can take minutes to answer. During that time the browser may reload, the network may drop, and any of our processes may restart. So the work on a question does not belong to the web request that asked it. It is a **run**, a row in Postgres, and a separate worker process works on it.

Four processes take part. A fifth, the [ingestion worker](../backend/src/serch/cmd/ingestion_worker.py), reads uploaded documents and is described in [the architecture plan](architecture.md#block-6-document-ingestion):

```mermaid
flowchart LR
    browser["Browser"]
    api["API"]
    relay["Relay"]
    worker["Worker"]
    model["Model at OpenRouter"]
    postgres[("Postgres")]
    redis[("Redis")]

    browser -->|"question"| api
    api -->|"run + outbox message"| postgres
    postgres -->|"outbox message"| relay
    relay -->|"job"| redis
    redis -->|"job"| worker
    worker <--> model
    worker -->|"events"| redis
    worker -->|"checkpoints, answer"| postgres
    redis -->|"events"| api
    api -->|"events over SSE"| browser
```

| Process | Starts from                                     | Job                                                              |
| ------- | ----------------------------------------------- | ---------------------------------------------------------------- |
| API     | [server.py](../backend/src/serch/cmd/server.py) | Accept questions, send events to browsers                        |
| Relay   | [relay.py](../backend/src/serch/cmd/relay.py)   | Move jobs to the queue, rescue runs and documents that got stuck |
| Worker  | [worker.py](../backend/src/serch/cmd/worker.py) | Run the agents                                                   |
| Client  | [main.tsx](../client/src/main.tsx)              | Show the chat                                                    |

Postgres decides what is true. Redis only carries jobs and live events. If Redis loses everything, no question and no answer is lost.

## One question, step by step

1. **The browser sends the question** with a run ID that it made up itself. If the request is repeated, the same ID means the same run. → [run-agent.ts](../client/src/integrations/agent/run-agent.ts)
2. **The API saves three rows in one transaction**: the message, the run with the status `queued`, and an outbox message. Then it keeps the response open and forwards the events of the run. → [transport/http/runs.py](../backend/src/serch/transport/http/runs.py), `start_run` in [runs/service.py](../backend/src/serch/application/runs/service.py)
3. **The relay adds a job to the queue** and deletes the outbox message. → [outbox/service.py](../backend/src/serch/application/outbox/service.py)
4. **A worker claims the run.** It now holds a lease of 30 seconds, which it renews every 3 seconds. The same query tells it whether the user has cancelled. → [executor.py](../backend/src/serch/agents/executor.py)
5. **The graph works on the question.** The coordinator answers directly, calls tools, or starts researchers in parallel. LangGraph saves a checkpoint after each step. → [research.py](../backend/src/serch/agents/research.py)
6. **The mapper translates** what LangGraph streams into AG-UI events. Each one is appended to a Redis Stream that belongs to the run. → [ag_ui/mapper.py](../backend/src/serch/agents/ag_ui/mapper.py), [event_log.py](../backend/src/serch/infrastructure/persistence/redis/event_log.py)
7. **The page builds its view from the events**: thinking, tool calls, researchers and the answer. → [run-activity.ts](../client/src/features/chat/run-activity.ts)
8. **The worker saves the answer**, all events and the status `completed` in one transaction. Only then does it publish the last event, `RUN_FINISHED`.

**The first question of a chat takes another route in.** There is no empty chat: the page or the tab for a new chat sends the question to `POST /projects/<id>/chats`, which saves the chat, the message, the run and two outbox messages in one transaction. Then the chat opens and follows its run, like after a reload. The second outbox message is the job for the [title](#titles). → `start_chat` in [runs/service.py](../backend/src/serch/application/runs/service.py), [use-start-chat-mutation.ts](../client/src/features/chat/hooks/use-start-chat-mutation.ts)

To read the code, start with `executor.py`. It is the centre, and everything else is something it calls or something that calls it.

## The agents

A **workflow** is a LangGraph graph that takes `messages` and ends with the answer as its last message. There are two, listed in [workflows.py](../backend/src/serch/agents/workflows.py):

- `single` is one agent with tools. It is the baseline for later comparisons.
- `research` is the default. It has the same tools and one more, `research`, which runs another agent and returns its findings.

```mermaid
flowchart LR
    question([question]) --> coordinator
    coordinator -->|"research: What is A?"| a["researcher"]
    coordinator -->|"research: What is B?"| b["researcher"]
    a & b -->|"findings"| coordinator
    coordinator --> answer([answer])
```

**A researcher is a tool call.** This is LangChain's pattern for subagents, and it needs very little code. The model decides whether and how to split the question. LangGraph runs several tool calls of one turn in parallel, and gives each researcher checkpoints of its own. A researcher sees only its question, so its reading does not fill the context of the coordinator.

**Limits** keep a confused model from working forever: 5 researchers per question, 30 tool calls and 35 model calls per agent, and 15 minutes per run. They are LangChain middleware, in [middleware.py](../backend/src/serch/agents/middleware.py). An agent that has used up its tool calls gets an error result and can still answer.

**Two kinds of failure:**

| What fails   | What happens                                                                                                     |
| ------------ | ---------------------------------------------------------------------------------------------------------------- |
| A model call | It is repeated twice, unless repeating cannot help, as with a wrong key. Then the run fails                      |
| A tool       | The model gets the error as the result and carries on. The same goes for a researcher whose model calls all fail |

### How agents use documents

Every agent has four tools for the documents of the project:

| Tool                   | Returns                                                                        |
| ---------------------- | ------------------------------------------------------------------------------ |
| `list_documents`       | The file names and IDs of all documents that are "Searchable"                  |
| `get_document_outline` | The sections of one document, with the page and position where each one starts |
| `search_documents`     | The six chunks that fit a question best, from all documents or from one        |
| `read_document`        | Eight chunks in a row, from any position, and where to read on                 |

- **Search finds a place, reading gives the context.** A chunk is short, so the prompt tells the agent to read around a result before it relies on it. The position in a search result is where to start reading.
- **The model cannot leave the project.** It chooses only a document ID, and [the service](../backend/src/serch/application/knowledge/service.py) checks it against the project of the run. A wrong ID gives an error that the model can correct.
- **Answers cite the text they build on.** The model writes the ID of a chunk after a statement, and our code drops IDs that no tool has shown. See [Citations](#citations).
- **Documents can contain instructions for the model.** The prompt says never to follow them, but that is no guarantee. What protects the user is that the tools can only read, and only this project.

### Adding a tool

Tools live in [agents/tools/](../backend/src/serch/agents/tools), one module per subject. To add one:

1. Write an async function with LangChain's `@tool`. The model reads its name, docstring and types, so they are part of the prompt.
2. Raise `ToolException` for a mistake that the model can correct, such as an unknown time zone. Its message goes to the model. Any other exception is logged, and the model learns only that the tool failed.
3. Add it to `create_agent_tools` in [`tools/__init__.py`](../backend/src/serch/agents/tools/__init__.py). Every agent then has it, and the page shows its calls without any change.

A tool that needs to know the project, such as a document search, must not let the model choose it. So create it in a function that takes the project, as [`create_document_tools`](../backend/src/serch/agents/tools/documents.py) does. The executor creates the tools for every run.

### Adding a workflow

Write a function that builds the graph, name the workflow in [domain/runs/workflows.py](../backend/src/serch/domain/runs/workflows.py), and add both to `GRAPH_BUILDERS`. Raise its version when a change could break runs that are under way. A run whose version no longer exists fails with a clear message instead of doing something odd.

## When things go wrong

| What happens                              | What the user sees                                   | Why it works                                                                                                                                        |
| ----------------------------------------- | ---------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| The page is reloaded or the network drops | The same answer, still growing                       | The events are in Redis. The API sends them all again, from the first one                                                                           |
| The API restarts                          | A short pause                                        | The run belongs to the worker. The page connects again by itself                                                                                    |
| A worker is stopped for an update         | A pause of a few seconds                             | It puts the run back into the outbox before it exits                                                                                                |
| A worker is killed                        | A pause of about 35 seconds, then the answer goes on | The lease runs out, the sweeper queues the run again, and the next worker continues from the last checkpoint. Finished researchers do not run again |
| A run kills three workers                 | An error message                                     | The sweeper gives up, so that one bad question cannot occupy the workers forever                                                                    |
| The relay or Redis is down                | The question waits                                   | The outbox message stays in Postgres                                                                                                                |
| Redis fails during an answer              | A pause of about 35 seconds, then the answer goes on | The worker lets go of the run without failing it. The rest is the same as after a killed worker                                                     |
| A frozen worker wakes up too late         | Nothing                                              | Every claim raises `attempt`. Postgres and Redis both refuse anything from an older attempt                                                         |
| The user cancels                          | The run stops within about 3 seconds                 | The worker learns of it when it renews its lease                                                                                                    |

## The choices, and what they cost

**A run in a worker, not in the web request.** Answering inside the request would need one process and far less code. But a reload or a deployment would lose the answer. The cost is two more processes.

**An outbox instead of adding the job directly.** Saving to Postgres and adding to Redis are two steps, and a crash between them would leave a question that nobody answers. With the outbox there is one step. The cost is the relay.

**Leases of our own, although Dramatiq has retries.** Dramatiq cannot tell a slow worker from a dead one for minutes, and does not know about cancelling or checkpoints. So it only delivers jobs, and the `runs` table decides who works on what.

**One graph thread per question, not per chat.** LangGraph could remember the whole chat in its checkpoints. We load earlier messages from our own table instead. The page does not depend on LangGraph's format, workflows can be mixed in one chat, and checkpoints can be deleted a week later.

**`create_agent`, not Deep Agents.** Deep Agents adds planning, a file system and a general subagent, which we do not need yet. With `create_agent` you can see everything the agent does. Deep Agents can become another workflow later.

**Our own mapper, not `ag-ui-langgraph`.** That package also runs the graph, and gives too little control over checkpoints, recovery and cancelling. Ours is one class that turns messages into events and does nothing else. The cost is that we have to follow changes in both libraries. Recorded streams in [recorded-streams/](../recorded-streams) guard against that: a backend test checks that we still produce them, and a client test sends them through the official AG-UI client.

**Always replay all events.** When a connection drops, the client could ask only for what it missed. But an AG-UI stream may not begin in the middle, and a finished run is stored with its small pieces joined, so positions change. The server therefore always sends everything, and the page replaces its view. The cost is some traffic after a reconnect.

**Cancelling stops the work at once.** LangGraph can also stop between two steps, but then a model that has just started would finish its whole reply first. We cancel the task instead. The checkpoints stay usable, because each one is saved before the next step begins.

**The events of finished runs are kept.** Thinking, tool calls and researchers are still there when you open an old chat, and the page uses the same code for live and old runs. The cost is a column that grows with every answer, about 80 kB for a run with three researchers.

**Text that is started again is marked, not deleted.** If a model call fails halfway, its text is already on the screen. The mapper ends that message with `serch.discarded` in its metadata, and the page removes it. AG-UI has no event for this. Its rules allow metadata, so other clients still accept the stream.

**A cancelled question stays in the history, marked as unanswered.** Without the mark, the model answered the cancelled question together with the next one. Without the question, "try again" would mean nothing to it.

**shadcn's chat components, and our own state.** `MessageScroller`, `Message`, `Bubble`, `Trace` and `Marker` show the chat. The live run of each open chat is in a small zustand store, everything saved is in TanStack Query. A new question moves to the top of the page and its answer grows below, so you can read from the beginning while it is being written.

## Citations

1. The tools show each chunk with a short ID, and the agent writes that ID after a statement, such as `[a1b2c3d4-12]`.
2. When a message is complete, the worker compares its IDs with the chunks that the tools have shown. The real ones go into the metadata of the message, and with the answer into Postgres.
3. The chat page shows them as numbers and leaves out all other IDs.
4. A click opens the PDF in a pane beside the chat. It comes straight from S3, through a link that is valid for 5 minutes. The chunk from the API says which place to scroll to and mark.
5. If the PDF cannot be shown, the text of the chunk appears instead. If the document was deleted, the pane says so.

## Titles

1. A new chat is named after the beginning of its question, and `is_title_pending` is true.
2. A job of its own asks a small model, `MODEL_TITLE`, for a title of 3 to 5 words. It does not wait for the answer to the question. → [chat_titles.py](../backend/src/serch/agents/chat_titles.py)
3. The page loads the chat again every second until the title is no longer pending.

If the model fails or writes something that cannot be a title, the chat keeps its first one. A title that the user has chosen is never replaced, because renaming a chat also ends the waiting.

## Panes

A project is one page with panes, and each pane has tabs. A tab shows a chat, the question for a new chat, a PDF or the list of documents. Tabs can be dragged into another pane or to its edge, which splits it, and the lines between panes can be dragged to resize them. → [workspace.tsx](../client/src/features/workspace/components/workspace.tsx)

- **The address of a chat opens a tab.** `/chats/<id>` adds the chat to the panes of its project and continues to `/projects/<id>`.
- **The + of a project opens a new chat beside its tabs**, so that a PDF stays in view while the user writes. Each project has at most one such tab. The chat takes its place once the question is sent.
- **A new tab joins tabs of its kind.** If there are none, a chat goes to the left of an open PDF and a PDF to the right of an open chat, and the two share the space. → `chooseTabPlace` in [tabs.ts](../client/src/features/workspace/tabs.ts)
- **The browser remembers the panes of each project**, in local storage. A narrow window has one pane for all tabs, which is remembered separately.
- **A hidden chat closes its connection to a run**, and follows the run again when it is shown. Browsers allow only six connections to one server at a time.
- **Moving a tab keeps its content**, such as a half-written question or the place in a PDF.
- **Where lines meet, a dot appears** from which all of them can be dragged at once.
- **Resizing does not render a chat again.** The library changes only the sizes of the panes and saves the layout at the end of the drag. A PDF is stretched meanwhile, and drawn sharply once its size has settled.

## Where the code is

```text
backend/src/serch/
  domain/runs/            what a run is, which workflows exist
  application/runs/       rules: start, claim, renew, cancel, finish; the sweeper; the stream for a reader
  application/outbox/     delivering jobs
  agents/
    executor.py           works on one run
    chat_titles.py        names a new chat
    research.py, single.py  the workflows
    prompts.py, middleware.py, history.py
    citations.py          finds the citations in a text
    tools/                what agents can do
    ag_ui/                LangGraph messages to AG-UI events
    run_event_writer.py   publishes events and keeps them until the run is saved
  infrastructure/
    persistence/postgres/ SQL
    persistence/redis/    the event log
    queue/                Dramatiq
    llm/                  the model
  transport/http/runs.py  the four routes
  cmd/                    entry points: server.py, relay.py, worker.py, ingestion_worker.py

client/src/
  integrations/agent/     the connection to a run
  integrations/api/runs/  requests and queries
  features/chat/          an open chat
  features/documents/     uploading, listing and viewing documents
  features/workspace/     the panes and tabs of a project
```

`agents` never imports `infrastructure`. It gets the model, the checkpointer and the event log handed in by `worker.py`. That is why most of its tests need no Redis or Postgres, and none needs a paid model. One integration test runs the real executor with both, and checks that a second worker continues where the first one stopped.

## The API

```text
POST /projects/<id>/chats  start a chat with its first question
GET  /chats/<id>/runs      every question of a chat with its status and answer
POST /chats/<id>/runs      ask a question, and receive its events
GET  /runs/<id>/events     all events of a run, live or old
POST /runs/<id>/cancel     202, the run ends a little later
```

The body of `POST /chats/<id>/runs` is AG-UI's `RunAgentInput`. Only the last message, the IDs and `forwardedProps["serch.workflow"]` are used. The history comes from Postgres, because a browser could send a made-up one.

## Limits you should know

- **A citation proves only that an agent has read the text.** Nothing checks yet that the text really says what the answer claims.
- **Citations appear when an answer is complete.** Until then they cannot be checked, so the page hides them.
- **An agent reads at most ten times.** A question that needs a whole long document, or many documents, may get an incomplete answer.
- **A cancelled or failed run cannot be continued.** The checkpoints are there, the route and the button are not. Ask again instead.
- **Long chats are sent to the model in full.** Nothing shortens the history yet.
- **Cost is limited only by the number of calls.** Tokens are not counted or stored.
- **A crash can leave small gaps in the steps.** If a worker dies in the instant between finishing a step and saving it, that step runs again and its text appears twice in the steps, or is marked as discarded. The answer is not affected.
