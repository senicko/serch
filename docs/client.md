# Client

The client is a React app in [client/](../client), built with Vite. This page explains its folders, its state, how it shows a live run, and the panes of a project. The rules for writing its code are in [client/AGENTS.md](../client/AGENTS.md).

## Folders

Imports point down this list. A feature never imports another feature. Routes put features together.

| Folder                                                                 | Contains                                                         |
| ---------------------------------------------------------------------- | ---------------------------------------------------------------- |
| [`routes/`](../client/src/routes)                                      | Pages, loading of data, the login check, composition of features |
| [`features/`](../client/src/features)                                  | One folder per subject, with components, hooks and stores        |
| [`integrations/api/`](../client/src/integrations/api)                  | Our API: `requests.ts` and `queries.ts` for each resource        |
| [`integrations/agent/`](../client/src/integrations/agent)              | The AG-UI connection to a run                                    |
| [`components/`](../client/src/components), [`lib/`](../client/src/lib) | Code that knows no feature. `components/ui/` is shadcn           |

## Routes

| Path                   | File                                                                                     | Shows                                                       |
| ---------------------- | ---------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| `/login`               | [login/route.tsx](../client/src/routes/login/route.tsx)                                  | Login by email                                              |
| `/`                    | [_app/index.tsx](../client/src/routes/_app/index.tsx)                                    | The question for a new chat, with a choice of the project   |
| `/projects/$projectId` | [projects/$projectId/route.tsx](../client/src/routes/_app/projects/$projectId/route.tsx) | A project: its chats and documents beside its panes         |
| `/chats/$chatId`       | [chats/$chatId/route.tsx](../client/src/routes/_app/chats/$chatId/route.tsx)             | Nothing. It opens the chat as a tab and goes to its project |

[`_app/route.tsx`](../client/src/routes/_app/route.tsx) surrounds all pages except the login. It asks for the current user and goes to `/login` if there is none.

## Features

| Feature                                         | Covers                                                                   | Start reading at                                                                           |
| ----------------------------------------------- | ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------ |
| [`auth`](../client/src/features/auth)           | Logging in and out                                                       | [login-code-form.tsx](../client/src/features/auth/components/login-code-form.tsx)          |
| [`projects`](../client/src/features/projects)   | The list of projects, and the list of chats to rename, select and delete | [project-list.tsx](../client/src/features/projects/components/project-list.tsx)            |
| [`chat`](../client/src/features/chat)           | An open chat: prompt, live run, steps, answers                           | [chat.tsx](../client/src/features/chat/components/chat.tsx)                                |
| [`documents`](../client/src/features/documents) | Uploading, listing, deleting and viewing                                 | [project-documents.tsx](../client/src/features/documents/components/project-documents.tsx) |
| [`workspace`](../client/src/features/workspace) | Panes and tabs, without knowing what they show                           | [workspace.tsx](../client/src/features/workspace/components/workspace.tsx)                 |

## State

| State                                             | Kept in                   | Code                                                                                             |
| ------------------------------------------------- | ------------------------- | ------------------------------------------------------------------------------------------------ |
| Everything that the server stores                 | TanStack Query            | `queries.ts` of each resource                                                                    |
| The live run of each visible chat                 | zustand                   | [use-live-run-store.ts](../client/src/features/chat/store/use-live-run-store.ts)                 |
| Panes and tabs of each project                    | zustand and local storage | [use-workspace-store.ts](../client/src/features/workspace/store/use-workspace-store.ts)          |
| Width of each column, and whether it is collapsed | zustand and local storage | [use-columns-store.ts](../client/src/routes/_app/-hooks/use-columns-store.ts)                    |
| Selected chats of the open project                | zustand                   | [use-chat-selection-store.ts](../client/src/features/projects/store/use-chat-selection-store.ts) |
| The login that waits for its login code           | zustand                   | [use-pending-login-store.ts](../client/src/features/auth/store/use-pending-login-store.ts)       |

[router.tsx](../client/src/router.tsx) sets up TanStack Query. A failed query is repeated twice, unless the API refused it with a 4xx status. An answer `login-required` to any request makes the app forget the user and show the login.

Two things are polled, because they change without a run: documents every three seconds while one is `queued` or `processing`, and a chat every second while its title is pending, for up to two minutes after the chat was created.

### Requests

All requests go through `fetchFromApi` in [http-api.ts](../client/src/integrations/api/http-api.ts). It sends the cookie and throws an `ApiError`. The `type` of the error is the [problem type](http-api.md#errors) of the API, or `unavailable` if there was no usable answer. The types of requests and responses are written by hand.

## A live run

```mermaid
flowchart LR
    agent["RunAgent<br/>connection"] --> receive["receiveRun<br/>collects events for 50 ms"]
    receive --> store["useLiveRunStore<br/>reduceRunEvent"]
    store --> run["ChatRun<br/>steps and answer"]
    receive -->|"when it ends"| cache["Query cache<br/>stored runs and events"]
    cache --> run
```

| Step                                                       | Code                                                                               |
| ---------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| Starts a run, or follows the active one of an opened chat  | [use-run-connection.ts](../client/src/features/chat/hooks/use-run-connection.ts)   |
| Connects, and connects again up to ten times               | [run-agent.ts](../client/src/integrations/agent/run-agent.ts)                      |
| Moves events into the store, and the result into the cache | [receive-run.ts](../client/src/features/chat/receive-run.ts)                       |
| Turns events into steps with a status                      | `reduceRunEvent` in [run-activity.ts](../client/src/features/chat/run-activity.ts) |
| Shows one question with its steps and answer               | [chat-run.tsx](../client/src/features/chat/components/chat-run.tsx)                |

- **`RunAgent` extends `HttpAgent` of `@ag-ui/client`,** which reads the stream and checks the order of its events. Reconnecting is our own. The server always sends all events, and `RUN_STARTED` resets the view.
- **Live and old runs use the same code.** An ended run is built from the events of `GET /runs/<id>/events`, which are loaded once the user opens its steps.
- **Closing the connection does not cancel the run.** That takes `POST /runs/<id>/cancel`. → [use-cancel-run-mutation.ts](../client/src/features/chat/hooks/use-cancel-run-mutation.ts)
- **The first question of a chat** goes through [use-start-chat-mutation.ts](../client/src/features/chat/hooks/use-start-chat-mutation.ts). If it fails and the user sends it again, it keeps its run ID, so there is never a second chat.

### What the user sees

| Part                                        | Component                                                                       | Events                                         |
| ------------------------------------------- | ------------------------------------------------------------------------------- | ---------------------------------------------- |
| Thinking, texts and tool calls              | [step-list.tsx](../client/src/features/chat/components/step-list.tsx)           | `REASONING_*`, `TEXT_MESSAGE_*`, `TOOL_CALL_*` |
| Calls that run in parallel, and researchers | [call-group.tsx](../client/src/features/chat/components/call-group.tsx)         | `TOOL_CALL_*`, `SUBAGENT_*`                    |
| The answer                                  | [cited-markdown.tsx](../client/src/features/chat/components/cited-markdown.tsx) | The last text of the main agent                |
| The input, with send and cancel             | [prompt-form.tsx](../client/src/features/chat/components/prompt-form.tsx)       | -                                              |

Tool calls of one message of the model run in parallel, so they are shown as one block. `parentMessageId` of `TOOL_CALL_START` tells which calls belong together. A researcher always gets a block, and a tool call only if it is not alone. → `groupParallelCalls` in [run-activity.ts](../client/src/features/chat/run-activity.ts)

Model output is rendered only by [markdown.tsx](../client/src/components/markdown.tsx). Results of tools are plain text, because documents are untrusted.

A new question moves to the top and its answer grows below it. The page does not follow the end of the text.

## Citations

[citations.ts](../client/src/features/chat/citations.ts) replaces the IDs in an answer with numbers. IDs that the server has not confirmed are hidden, and so are all IDs until the answer is complete.

A click opens the PDF as a tab. [document-viewer.tsx](../client/src/features/documents/components/document-viewer.tsx) then loads the chunk, scrolls to its region and marks it. If the PDF cannot be shown, the text of the chunk appears instead.

## Columns

| Column   | Shows                                      | Component                                                                                        |
| -------- | ------------------------------------------ | ------------------------------------------------------------------------------------------------ |
| Projects | The account and all projects, on each page | [app-sidebar.tsx](../client/src/routes/_app/-components/app-sidebar.tsx)                         |
| Project  | The name, chats and documents of a project | [project-panel.tsx](../client/src/routes/_app/projects/$projectId/-components/project-panel.tsx) |

Both are placed by [column-layout.tsx](../client/src/routes/_app/-components/column-layout.tsx). The layout of a project lies inside the layout of the app. Every list in a column is a `ListSection` of [list-section.tsx](../client/src/components/list-section.tsx).

- **The user drags the edge of a column to resize it.** The limits are in [resizable-column.tsx](../client/src/routes/_app/-components/resizable-column.tsx). Dragging far beyond the smallest width collapses the column.
- **The edge of a collapsed column glows near the pointer,** and the column can be pulled out of it or opened with a click. If both are collapsed, the project comes out first, and then the projects. → [column-edge.tsx](../client/src/routes/_app/-components/column-edge.tsx)
- **Widths are saved in pixels after a drag,** so a collapsed column gets back the width it had, and the size of the window does not change it.
- **A window narrower than 768 pixels has no columns.** The projects cover the page when opened. The project lies above its panes, with a button for its lists.

## Panes

A project is one page, whose panes fill the space beside its column. Each pane has tabs. A tab shows a chat, the question for a new chat or a PDF. The layout comes from the `Workspace` component of `react-resizable-panels`.

- **Open a tab with `openTab` of `useWorkspaceStore`.** The change waits in the store if the project is not on the screen.
- **`chooseTabPlace` in [tabs.ts](../client/src/features/workspace/tabs.ts) decides where it opens.** It joins tabs of its kind. Otherwise it gets its own pane, with chats to the left of PDFs.
- **The route decides what a tab shows,** in [projects/$projectId/route.tsx](../client/src/routes/_app/projects/$projectId/route.tsx).
- **A hidden chat closes its connection,** and follows its run again when it is shown. Browsers allow only six connections to one server over HTTP/1.1.
- **Moving a tab keeps its content,** such as a half-written question or the place in a PDF.
- **A window narrower than 768 pixels has one pane** for all tabs. The layout is saved separately. → [use-workspace-layout.ts](../client/src/features/workspace/hooks/use-workspace-layout.ts)
- **The open tab is a window in the tab bar,** drawn by [open-tab-window.tsx](../client/src/features/workspace/components/open-tab-window.tsx). Content shows through it if it scrolls up behind the bar, by the height in `--top-inset`. Chats and PDFs do. The tab and its pane cast a soft shadow on the bar, set by `--shade` and `--blur` in [open-tab-window.css](../client/src/features/workspace/components/open-tab-window.css).
- **Every page has its own [top-bar.tsx](../client/src/routes/_app/-components/top-bar.tsx),** with the button for the sidebar. The layout adds one while there is no page, such as after an error.
- **Panes are resized once the user lets go of a line.** Until then only a preview of the line moves, because Safari is too slow to draw a chat and a PDF in every size.
- **Where lines between panes meet,** [junction-area.tsx](../client/src/features/workspace/components/junction-area.tsx) lets the user drag all of them at once.

## PDFs

[pdf-viewer.tsx](../client/src/components/pdf-viewer.tsx) wraps the viewer of PDF.js, which is loaded only when a PDF is opened. The file comes straight from S3 through a link that is valid for five minutes. Pages are drawn with the GPU. While a column or the window is resized, they are stretched, and drawn sharply once the size has settled.

## Add a kind of tab

1. Add it to `TabContent`, `TAB_KINDS`, `getTabId` and `chooseTabPlace` in [tabs.ts](../client/src/features/workspace/tabs.ts).
2. Show its content in the [route of the project](../client/src/routes/_app/projects/$projectId/route.tsx), and its title in [tab-title.tsx](../client/src/routes/_app/projects/$projectId/-components/tab-title.tsx).
