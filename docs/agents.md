# Agents

Agents answer the question of a [run](runs.md). This page covers the workflows, their tools and limits, how their output becomes AG-UI events, and how citations and chat titles are made. All of it is in [backend/src/serch/agents/](../backend/src/serch/agents).

## Code

| Part                                | Code                                                                                                                                       |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| Names and versions of workflows     | [domain/runs/workflows.py](../backend/src/serch/domain/runs/workflows.py)                                                                  |
| Choice of the graph for a run       | `build_graph` in [workflows.py](../backend/src/serch/agents/workflows.py)                                                                  |
| `single` and `research`             | [single.py](../backend/src/serch/agents/single.py), [research.py](../backend/src/serch/agents/research.py)                                 |
| Shared parts of the prompts         | [prompts.py](../backend/src/serch/agents/prompts.py)                                                                                       |
| Limits, retries and errors of tools | [middleware.py](../backend/src/serch/agents/middleware.py)                                                                                 |
| Tools                               | [tools/](../backend/src/serch/agents/tools)                                                                                                |
| LangGraph output to AG-UI events    | [ag_ui/mapper.py](../backend/src/serch/agents/ag_ui/mapper.py), [ag_ui/open_message.py](../backend/src/serch/agents/ag_ui/open_message.py) |
| Citations                           | [citations.py](../backend/src/serch/agents/citations.py), [chunk_ids.py](../backend/src/serch/domain/knowledge/chunk_ids.py)               |
| Chat titles                         | [chat_titles.py](../backend/src/serch/agents/chat_titles.py)                                                                               |
| Chat model                          | [llm/openrouter.py](../backend/src/serch/infrastructure/llm/openrouter.py)                                                                 |

## Workflows

A workflow is a LangGraph graph that takes `messages` and ends with the answer as its last message. That is the only rule. Anything else in its state is private.

| Workflow   | What it is                                                                           | Used by                                                                      |
| ---------- | ------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------- |
| `research` | A coordinator with all tools, which can also give parts of a question to researchers | Every question from the client, because it is the default                    |
| `single`   | One agent with all tools, as a baseline for comparisons                              | API clients that ask for it, and [scripts/ask.py](../backend/scripts/ask.py) |

A client chooses a workflow with `forwardedProps["serch.workflow"]` in `POST /chats/<id>/runs`. Our client has no control for it. The first question of a chat always uses the default.

### Researchers

```mermaid
flowchart LR
    question([question]) --> coordinator
    coordinator -->|"research: What is A?"| a["researcher"]
    coordinator -->|"research: What is B?"| b["researcher"]
    a & b -->|"findings"| coordinator
    coordinator --> answer([answer])
```

A researcher is a tool call. The coordinator's `research` tool runs another agent and returns its last message. The model decides whether and how to split a question.

- Several `research` calls in one turn run in parallel, and each researcher has checkpoints of its own.
- A researcher sees only its question, not the chat. Its reading does not fill the context of the coordinator.
- The coordinator answers from the findings and keeps their citations. Its prompt tells it to read again only if findings contradict each other or leave something out.
- A researcher has the document and date tools, but cannot start other researchers.

## Limits and errors

| Limit                        | Value      | When it is reached                                          |
| ---------------------------- | ---------- | ----------------------------------------------------------- |
| Researchers for one question | 5          | Further calls get an error result                           |
| Tool calls of one agent      | 30         | Further calls get an error result, and the agent can answer |
| Model calls of one agent     | 35         | The agent fails                                             |
| Silence of the model         | 60 seconds | The model call fails                                        |
| One run                      | 15 minutes | The run fails with `run-timed-out`                          |

The calls are counted by LangChain middleware in the checkpoints, so the limits also hold after a crash.

| What fails      | What happens                                                                                                               |
| --------------- | -------------------------------------------------------------------------------------------------------------------------- |
| A model call    | It is repeated twice, unless that cannot help, as with a wrong key. Then the agent fails                                   |
| The coordinator | The run fails                                                                                                              |
| A researcher    | The coordinator gets an error result and answers with what it has                                                          |
| A tool          | The model gets the message of a `ToolException`. Any other error is logged, and the model learns only that the tool failed |

## Tools

Every agent has these tools. The researchers of `research` have them too.

| Tool                   | Returns                                                                      |
| ---------------------- | ---------------------------------------------------------------------------- |
| `list_documents`       | File names and IDs of all documents that can be searched                     |
| `get_document_outline` | The sections of a document, with the page and position where each one starts |
| `search_documents`     | The six chunks that fit best, from all documents or from one                 |
| `read_document`        | Eight chunks in a row from a position, and where to read on                  |
| `get_current_time`     | Date and time in a time zone                                                 |
| `count_days_between`   | Days from one date to another                                                |

- **Search finds a place, reading gives the context.** The prompt tells agents to read around a search result before they rely on it.
- **A tool never lets the model choose the project.** The document tools are created for one run and know its project. `KnowledgeService` checks every document ID against it.
- **Documents may contain instructions for the model.** The prompt says never to follow them, which is no guarantee. What protects the user is that the tools can only read, and only this project.

### Add a tool

1. Write an async function with LangChain's `@tool` in a module of [tools/](../backend/src/serch/agents/tools). The model reads its name, docstring and types.
2. Raise `ToolException` for a mistake that the model can correct. Its message goes to the model.
3. If the tool needs the project, create it inside a function that takes the project, as `create_document_tools` does.
4. If it shows chunks, use `response_format="content_and_artifact"` and return their IDs as the artifact. Otherwise they cannot be cited.
5. Add it to `create_agent_tools` in [tools/\_\_init\_\_.py](../backend/src/serch/agents/tools/__init__.py).

The client shows calls of a new tool without any change.

### Add a workflow

1. Write a function that builds the graph, like `build_single_graph`.
2. Name the workflow in [domain/runs/workflows.py](../backend/src/serch/domain/runs/workflows.py).
3. Add both to `GRAPH_BUILDERS` in [workflows.py](../backend/src/serch/agents/workflows.py).

Raise the version of a workflow when a change could break runs under way, such as removing or renaming a node. Runs of the old version then fail with `workflow-unavailable` instead of continuing wrongly.

## AG-UI events

[AG-UI](https://docs.ag-ui.com/introduction) is the protocol between agents and browser. `AgUiMapper` is the only code that knows both its events and LangGraph's output. The executor adds the first and the last event.

| What happens       | Events                                                                                                       |
| ------------------ | ------------------------------------------------------------------------------------------------------------ |
| A run starts       | `RUN_STARTED`                                                                                                |
| The model thinks   | `REASONING_START`, `REASONING_MESSAGE_START`, `_CONTENT`, `_END`, `REASONING_END`                            |
| An agent writes    | `TEXT_MESSAGE_START`, `_CONTENT`, `_END`                                                                     |
| A tool is called   | `TOOL_CALL_START`, `_ARGS`, `_END`, then `TOOL_CALL_RESULT`                                                  |
| A researcher works | `SUBAGENT_STARTED`, then `SUBAGENT_FINISHED` or `SUBAGENT_ERROR`. Its other events carry its `subagentRunId` |
| A run ends         | `RUN_FINISHED` with the outcome `success` or `cancelled`                                                     |
| A run fails        | `RUN_ERROR` with the `error_code` of the run                                                                 |

AG-UI has no fields for some things, so we put them into `metadata`:

| Key                | On                                       | Meaning                                                         |
| ------------------ | ---------------------------------------- | --------------------------------------------------------------- |
| `serch.citations`  | `TEXT_MESSAGE_END`, and stored answers   | IDs of the cited chunks                                         |
| `serch.discarded`  | End of a message, reasoning or tool call | The model call broke off, and another attempt replaces the item |
| `serch.isError`    | `TOOL_CALL_RESULT`                       | The tool failed                                                 |
| `serch.readChunks` | `TOOL_CALL_RESULT`                       | IDs of the chunks that the tool has shown                       |

The `research` tool puts its call ID into the metadata of its researcher. The mapper uses it to tell parallel researchers apart.

The streams in [recorded-streams/](../recorded-streams) guard this contract. [A backend test](../backend/tests/unit/agents/test_recorded_streams.py) checks that the mapper still produces them, and client tests send them through the official AG-UI client.

## Citations

1. A chunk has the ID `<document ID>-<position>`. Tools show agents only its end, such as `a1b2c3d4-12`, because a small model copies it correctly.
2. The agent writes the ID in square brackets after a statement. The coordinator keeps the citations of its researchers.
3. When a message is complete, `CitationFinder` keeps only the IDs of chunks that it knows. Those are chunks that a tool has shown in this run, also in earlier attempts, and chunks that an earlier answer in the chat cites.
4. The full IDs go into the metadata of the message, and with the answer into `messages.citations`. The stored text stays as the model wrote it.
5. The client turns known IDs into numbers and hides all others. A click opens the PDF at the place. See [Client](client.md#citations).

A citation proves that an agent has read the chunk. Nothing checks yet that the chunk supports the statement.

## Chat titles

A new chat is named after the beginning of its question, and `is_title_pending` is true. A separate job then replaces the title.

1. `ChatTitleWriter` asks `MODEL_TITLE` for 3 to 5 words. It does not wait for the answer to the question.
2. If the model fails twice, takes longer than 20 seconds or writes something unusable, the chat keeps its first title.
3. Either way `is_title_pending` becomes false. The client asks for the chat every second until then, but only while the chat is less than two minutes old. A later title shows once the chats load again.

Renaming a chat also ends the waiting, so a title that the user has chosen is never replaced.

## Chat models

`create_chat_model` is the only place that creates one. It changes defaults of `ChatOpenRouter` that would hide failures:

| Default of the library                                     | What we do                                            |
| ---------------------------------------------------------- | ----------------------------------------------------- |
| A cut-off answer counts as complete                        | `require_finish_signal=True` raises an error          |
| So does an answer during which the provider fails          | `OpenRouterChatModel` raises an error                 |
| Server errors are retried inside the SDK for up to an hour | Those retries are off. The middleware retries instead |
| Requests carry the name and address of LangChain           | Both are left out                                     |

Requests go only to providers that do not store prompts and that support every parameter we use.

## Limits

- **Cost is limited only by the number of calls.** Tokens are not counted or stored.
- **An agent can run out of tool calls.** A question about many documents may then get an incomplete answer.
