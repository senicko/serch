# Decisions

This page says why serch is built the way it is, and what each choice costs. The pages it links to explain how each part works.

One rule is behind most of them. Where a shortcut could lose or corrupt data, we use the reliable solution from the start. Where we accept a limit, the documentation says so.

## Structure

**One codebase with several processes, not microservices.** The parts have clear boundaries as Python packages, and debugging stays simple. The cost is discipline, which Import Linter partly replaces. → [Architecture](architecture.md)

**Protocols only for what is replaced or mocked.** Services have no Protocol, because each has one implementation. There are no fake repositories, because they cannot test locks or constraints. There is no generic repository, because each subject needs different queries.

**Async code from the route to the driver.** An open answer stream mostly waits, and costs almost nothing this way. The cost is that one blocking call stalls every request. Ruff's `ASYNC` rules and ty catch most mistakes.

**Raw SQL with psycopg, not an ORM.** Every query is visible. In return, no tool catches a misspelled column, so every query needs a test against a real Postgres.

**Sessions in Postgres, not JWTs.** A session can be ended at once, and the cookie also works for streams. The cost is protection against cross-site requests. → [Login and sessions](http-api.md#login-and-sessions)

**Login codes by email, not passwords.** There is nothing to store or reset. The cost is that login depends on email, and whoever reads the inbox can log in.

## Runs

**A run belongs to a worker, not to the web request.** Answering inside the request would need far less code. But a reload or a deployment would lose the answer. The cost is two more processes. → [Runs](runs.md)

**An outbox, not a direct call to the queue.** A crash between saving to Postgres and adding to Redis would leave a question that nobody answers. The cost is the relay. Procrastinate, a queue inside Postgres, would need no relay, but was looking for maintainers. → [Outbox](architecture.md#outbox)

**Our own leases, although Dramatiq has retries.** Dramatiq cannot tell a slow worker from a dead one for minutes, and knows nothing about cancelling or checkpoints. So it only delivers. → [Lease and attempt](architecture.md#lease-and-attempt)

**Redis Streams, not pub/sub.** A stream keeps its events, so a reloaded page can catch up.

**SSE through `fetch`, not `EventSource` or WebSockets.** AG-UI starts a run with a POST, which `EventSource` cannot send. The cost is that our client has to reconnect by itself.

**A reader always gets all events.** Asking only for the missed ones would save traffic. But an AG-UI stream may not begin in the middle, and stored events are joined, so their positions change.

**Events of ended runs stay in Postgres.** Thinking, tool calls and researchers are still there in an old chat, and the client needs only one way to show them. The cost is a column that grows with every answer.

**Cancelling stops the work at once.** LangGraph can stop between two steps, but a model that has just started would then finish its whole reply. Cancelling the task is safe, because each checkpoint is saved before the next step begins.

**Text that is started again is marked, not deleted.** It is already on the screen when a model call breaks off, and AG-UI has no event to remove it. Metadata is allowed, so other clients still accept the stream.

**One graph thread per question, not per chat.** LangGraph could remember the whole chat. We load earlier messages from our own table instead. Then the client does not depend on LangGraph's format, a chat can mix workflows, and checkpoints can be deleted after a week.

**A question that was not answered stays in the history, with a note.** Without the note, the model answered it together with the next one. Without the question, "try again" would mean nothing.

## Agents

**`create_agent`, not Deep Agents.** Deep Agents adds planning, a file system and a general subagent, which we do not need yet. With `create_agent`, everything the agent does is visible. Deep Agents can become another workflow later. → [Agents](agents.md)

**A workflow is a LangGraph graph, with no Protocol of our own.** Comparing workflows is the purpose of this project, so they must be easy to replace. One rule about `messages` is enough for that.

**Researchers next to a single agent.** Researchers keep their reading out of the coordinator's context and work in parallel. They cost more tokens, and details can get lost in their findings. `single` stays as the baseline that they have to beat.

**Our own mapper, not `ag-ui-langgraph`.** That package also runs the graph, and gives too little control over checkpoints, recovery and cancelling. The cost is following changes in both libraries. Recorded streams guard against that. → [AG-UI events](agents.md#ag-ui-events)

**Short chunk IDs in the text as citations.** They cost few tokens, and a small model copies them correctly. Our code then checks them, which a model cannot fake.

**OpenRouter with Mistral models.** One key gives access to many models, and one vendor sees all texts. The cost is a network hop, and providers of the same model that can differ.

## Documents

**A fixed pipeline, not an agent.** The steps are known. An agent would add cost and surprises. → [Ingestion](documents.md#ingestion)

**The browser uploads straight to S3.** The API never holds a file and stays free. The cost is three requests instead of one, and cleaning up unfinished uploads.

**Files in S3, not on a disk.** The API and the workers can then run on different machines. The cost is one more service.

**The preview of the AWS SDK v4.** It is async without a wrapper from the community. AWS does not support it in production yet, so its version is pinned. It cannot sign links, so `botocore` does that.

**Docling, not PyMuPDF.** Docling understands sections and tables, and its license is MIT. The cost is about 1.5 GB of packages and models, up to 4 GB of memory, and time.

**Docling in a child process.** A thread cannot be stopped, but a process can. The cost is copying the file and its result between processes.

**LanceDB in S3, not a server.** Every process can use it, and nothing new has to run. The cost is speed compared to a local disk.

**One table for all projects.** Maintenance is simpler. The cost is that projects are separated only by our filter, so Postgres decides which documents a search may see.

**The client asks for the status of documents.** AG-UI events need a chat, which an upload does not have.

## Client

**React, not templates on the server.** It suits live answers better. The cost is a second toolchain. → [Client](client.md)

**`@ag-ui/client` without a chat framework.** assistant-ui and CopilotKit bring a ready chat, but also their own structure, state and size. We build the chat with shadcn's components.

**Panes with `react-resizable-panels`.** Its `Workspace` has tabs, splits and dragging, and keeps the content of a tab alive while it moves. Atlassian's Pragmatic drag and drop only reports drags, so we would have to build the rest.

**The viewer of PDF.js.** It draws only the pages near the visible ones, and their text can be selected.

## Further reading

- [Architecture Patterns with Python](https://www.cosmicpython.com/book/preface) on layers and the unit of work
- [Transactional outbox](https://microservices.io/patterns/data/transactional-outbox.html) and [idempotent consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html)
- [Building effective agents](https://www.anthropic.com/research/building-effective-agents)
- [LangGraph checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers), [fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance) and [backward compatibility](https://docs.langchain.com/oss/python/langgraph/backward-compatibility)
- [AG-UI 1.0](https://docs.ag-ui.com/spec/1.0/index.md)
- [LanceDB consistency](https://docs.lancedb.com/oss/v0-42-1/tables/consistency.md) and [hybrid search](https://docs.lancedb.com/search/hybrid-search)
- [OWASP on prompt injection](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
