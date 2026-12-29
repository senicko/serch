# Roadmap

This page lists what serch does not do yet. **Nothing here describes existing code.** All other pages do.

| Milestone                                                     | State                                                                |
| ------------------------------------------------------------- | -------------------------------------------------------------------- |
| 1. Login, projects and chats                                  | Done                                                                 |
| 2. One agent, asked from the terminal                         | Done                                                                 |
| 3. Outbox, relay, worker and recoverable runs                 | Done                                                                 |
| 4. Chat with live answers                                     | Done, except for [continuing a run](#continuing-runs-and-interrupts) |
| 5. Ingestion and search                                       | Done, except for the [evaluation](#evaluation)                       |
| 6. Search tools and citations                                 | Done                                                                 |
| 7. More [workflows](#more-workflows), and the first interrupt | Not started. `research` was built instead of waiting for them        |
| 8. [Subject graph](#facts-and-the-subject-graph)              | Not started                                                          |

## Continuing runs and interrupts

AG-UI ends a run when it asks the user something, and the answer arrives as a new run. That new run has to continue the checkpoints of the old one. The table `runs` is ready for this with `graph_thread_id` and the status `interrupted`.

| Situation                                    | Planned                                                                 |
| -------------------------------------------- | ----------------------------------------------------------------------- |
| The user continues a cancelled or failed run | A new run with `serch.continueRunId` in `forwardedProps`                |
| The user answers an interrupt                | A new run with AG-UI's `resume`, passed on as `Command(resume=answers)` |
| The user asks something else instead         | A new graph thread. The interrupt is marked as cancelled                |

An interrupt expires with its checkpoints after seven days. A run must not continue with another version of its workflow.

## More workflows

| Workflow   | Idea                                                                                                 | Strength                | Weakness                               |
| ---------- | ---------------------------------------------------------------------------------------------------- | ----------------------- | -------------------------------------- |
| `parallel` | The model splits the question once. Researchers work in parallel, then one step joins their findings | Fast and predictable    | Researchers cannot build on each other |
| `planned`  | The model writes a plan of tasks that can wait for each other, and our code checks and runs it       | Handles dependencies    | A bad plan harms the whole run         |
| `deep`     | A coordinator built with Deep Agents decides as it goes                                              | Adapts to what it finds | Hard to reproduce, and its cost varies |

- The client needs a control for choosing the workflow. The API already accepts it.
- To compare workflows, each run must also store its models, tokens and cost.
- Deep Agents adds file tools and a general subagent by default. Limit the tools of every agent, and never use its shell or file system.

Two more agents are planned. A graph analyst would use the subject graph, and a citation checker would test whether a chunk supports the statement that cites it.

## Facts and the subject graph

After a document is `searchable`, a model extracts entities and facts, one call per section. The document then becomes `complete`.

- Every fact points to its evidence. A fact without a chunk is not stored.
- Entities, facts and evidence go into Postgres tables, not into a graph database.
- Merging entities such as "GPT-4" and "GPT 4" is a suggestion that can be undone.
- Agents get tools such as `find_entity` and `facts_about`.

## Evaluation

About 15 questions with known answers for one set of documents, run by hand after each change to chunking, models or agents. Without it, nobody can tell whether a change helped. It uses real models, so it costs money and its results vary.

It also has to answer whether researchers beat `single`, and whether another embedding model finds more.

## Smaller gaps

| Gap                                            | Today                                                                         |
| ---------------------------------------------- | ----------------------------------------------------------------------------- |
| Deleting a project together with its documents | `409` until the documents are deleted. `document_deletions` makes it possible |
| A command that embeds all documents again      | Each document has to be deleted and uploaded                                  |
| Shortening long chats                          | The whole history goes to the model                                           |
| Counting tokens and cost                       | Only the number of calls is limited                                           |
| Pagination                                     | Every list is returned in full                                                |
| Client types generated from the backend        | Written by hand                                                               |
| A limit for the size of stored events          | `runs.events` grows with every tool result                                    |

## Before the first deployment

- [ ] Test the file storage and the upload links with a real bucket at AWS
- [ ] Check whether the AWS SDK v4 has left its preview
- [ ] Test HTTPS, and cookies across subdomains
- [ ] Use separate database roles for migrations and the app
- [ ] Add a limit per IP address
- [ ] Use a mail server with encryption and a login
- [ ] Back up Postgres and the uploaded files, and test the restore
- [ ] Add alerts for old outbox messages and failed runs
- [ ] Try many users at once and very long chats, which nobody has done yet

## Open questions

- **Parsing.** Docling was tried on one paper. Two or three more are needed, one of them with many tables.
- **Plans.** Should `planned` always ask for approval, or only on request? Approval makes runs harder to compare.
- **Reconnecting.** AG-UI [discusses a standard](https://github.com/ag-ui-protocol/ag-ui/issues/2105). It may replace `GET /runs/<id>/events`.
