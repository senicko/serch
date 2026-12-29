# Start here

- Before you work in `backend/` or `client/`, read the `AGENTS.md` in that folder.
- Before you add, change, remove or review a test, read `docs/tests.md`. It says what is worth testing, which tests are noise and how to prove that a test works.
- `docs/README.md` maps each feature to its code and to the page that explains it. Read that page before you change the feature, and update it in the same commit.
- `docs/roadmap.md` is a plan. Do not treat it as a description of the code. All other pages in `docs/` describe the code that exists.
- Commit each finished change after its checks pass. Push only when asked.

# Naming

- A name makes sense at the call site, without opening the file it comes from.
- Functions start with a verb and name their object: `getLoginCodeErrorMessage`, not `errorMessage`.
- Booleans read as a yes/no question: `isLoginCodeSent`, not `codeSent`.
- One term per concept. It is "login code", not "OTP" or "email code". Plain `code` is only for locals, parameters and fields whose context is already login.
- Do not repeat what the owner says: `SessionCookie.read`, not `SessionCookie.read_session_cookie`.
- API paths, JSON fields, problem types and database names are contracts. Do not rename them for style.

# Comments

These apply to Python docstrings and JSDoc.

- A comment describes the thing it is attached to. It must make sense in an editor tooltip, where the code around it is not visible.
- The first sentence says what the thing is or does. Never open with a detail, an edge case or one field: not "`title` is None only if it was left out" on `CreateChatRequest`.
- Stop after that sentence if you can. Do not follow it with a paragraph about edge cases, mechanisms or reasons.
- Put what a caller must know into `Args:`, `Returns:` and `Raises:`, or `@param`, `@returns` and `@throws`. Add a separate sentence only for a rule that the caller must follow, such as the order of calls.
- The docstring of an agent tool is part of the prompt, so write it for the model.
- Write plain sentences that end with a period. Do not join or list ideas with colons, semicolons, dashes, parentheses or other symbols. Use them only where the format or the meaning needs them, such as `Raises:` entries and code.
- Put a note about one field on that field, not on its class.
- Leave the comment out if the name and types already say it, or if it only repeats a check in the code.

# Domain terms

Use these names in code, docs and UI texts. Contracts and names fixed by a library, such as AG-UI's `threadId`, stay as they are.

| Term             | Means                                                      | Do not say                           |
| ---------------- | ---------------------------------------------------------- | ------------------------------------ |
| document         | A file in a project, with its ingestion status             | paper, upload, corpus                |
| ingestion        | Turning a document into chunks and facts                   | indexing                             |
| chunk            | A piece of a document that can be searched                 | passage, snippet                     |
| citation         | A chunk that an answer refers to                           | source, reference                    |
| evidence         | A chunk that supports a fact                               | citation, source                     |
| finding          | A researcher's claim, with its chunks                      | fact, result                         |
| chat             | A series of messages in a project                          | conversation, thread                 |
| message          | What the user or assistant said in a chat                  | Others need a prefix: outbox message |
| question, answer | The user message that starts research, and the final reply | query, response                      |
| run              | Work on one question, seen as one stream from start to end | job, execution                       |
| job              | Background work delivered by the queue                     | task, run                            |
| workflow         | A research method the user can choose, such as `research`  | research graph, pipeline             |
| graph thread     | The checkpoints of one question, over one or more runs     | thread                               |
| interrupt        | A run ending to ask the user something                     | open question, pause                 |
| cancel           | The user ends a run. Continuing it creates a new run       | stop, abort                          |
| researcher       | An agent that a workflow gives part of a question          | subagent, worker                     |
