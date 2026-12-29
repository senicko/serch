# Writing tests

A test is worth keeping if it fails when we break a decision **we** made, and only then. More tests are not better. A test that cannot catch a realistic mistake costs time on every change and gives false confidence.

This guide says what to test and how. The commands and folders are in `backend/AGENTS.md` and `client/AGENTS.md`. [Kinds of tests](#kinds-of-tests) says what each kind uses and when it runs.

## Before you write a test

Answer these questions in order. Stop at the first one that says no test.

1. **Whose decision is it?** Name the rule or branch in our code. If only Node, the browser, FastAPI, Pydantic, Postgres, React or TanStack could break it, write no test.
2. **Which realistic mistake would it catch?** For example a flipped condition, a missing `WHERE user_id` or a wrong status. If you cannot name one, write no test.
3. **Would anyone notice?** If no user, API client or operator would, write no test.
4. **Does something cheaper prove it already?** Types, linters, import-linter, the build or another test may do so. A second test is justified only if it proves something different, such as the real SQL.

## Ours or theirs

| Do not test                               | Test                                                                             |
| ----------------------------------------- | -------------------------------------------------------------------------------- |
| `fetch` sends a cookie                    | Logging out makes a copied session cookie useless on the server                  |
| FastAPI can set cookie attributes         | Our login response sets `HttpOnly`, `Secure` and `SameSite`, once                |
| Pydantic rejects many kinds of bad emails | Our endpoint refuses one bad email                                               |
| Pydantic reads settings                   | The app refuses to start with an unsafe setting, and does not reveal it          |
| Postgres enforces a constraint            | Our service turns the violation into the right domain error                      |
| TanStack Query retries and caches         | Our rule for which errors are retried, and what is dropped when the user changes |
| `fetch` rejects without a network         | Our client reports network failures and foreign error pages as unavailable       |
| The `@/` alias resolves                   | Nothing. The build fails without it                                              |

## Noise

Do not write these. Remove them when you find them.

- **Mock echo.** The mock returns a project, and the test checks that the project comes back.
- **Copied expectation.** The expected value is a constant or function imported from the code under test. The limit can then change from 5 to 500 unnoticed.
- **Call list.** The test checks which internal methods ran, not what came out.
- **Internals.** The test reads private members, component state or CSS classes.
- **Matrix of one rule.** Many inputs or endpoints that all fail for the same mistake. Keep one case for each mistake.
- **Trivial code.** Constants, setters, query keys, pass-through methods and shadcn components.
- **No claim.** The test only shows that something renders or does not throw.
- **Broad snapshot.** Nobody reads it when it fails.

## Kinds of tests

| Kind                                                                   | Uses                                                                                                   | Runs                                                       |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------- |
| Backend unit, [tests/unit](../backend/tests/unit)                      | Only our code. Protocols are mocked, chat models are fake, and graphs keep their checkpoints in memory | For every pull request                                     |
| Backend integration, [tests/integration](../backend/tests/integration) | Real Postgres, Redis, SeaweedFS, LanceDB, Mailpit and Docling. Models are fake and vectors fixed       | On your machine before merging, and after a push to `main` |
| Client, [tests](../client/tests)                                       | Vitest and Testing Library in jsdom. Only `fetch` is replaced                                          | For every pull request                                     |

- Integration tests are slow, so pull requests do not wait for them. The price is that a broken query can reach `main` if nobody ran them before merging.
- No test calls OpenRouter, so tests are free and repeatable. Answers of real models belong in the [evaluation](roadmap.md#evaluation), which does not exist yet.
- For Docling we test our part, which is that text, sections and positions end up in the right chunks.
- [recorded-streams/](../recorded-streams) holds event streams that backend and client tests share.

## Which kind of test

Use the cheapest kind that can really fail for the mistake.

| What you want to prove                                   | Kind                                                                          |
| -------------------------------------------------------- | ----------------------------------------------------------------------------- |
| A rule or branch in the domain or a service              | Backend unit                                                                  |
| An error becomes the right status and problem type       | Backend unit, through a client that calls the app directly                    |
| Every route requires a login                             | Backend unit, over all registered routes with an explicit list of public ones |
| SQL, ordering, cascades, rollback, locks and races       | Backend integration                                                           |
| Another user cannot see or change something              | Backend integration, because the check is in the SQL                          |
| A time limit or lifetime                                 | Backend integration, with the stored times moved into the past                |
| A successful API response                                | Backend integration. A unit test would only echo the mocked service           |
| A client function, such as error mapping or a cache rule | Client, called directly                                                       |
| A form, dialog, page error or redirect                   | Client, in the opened app                                                     |

## What must be covered

These mistakes are expensive or silent, so new code of these kinds always needs tests.

- **Ownership.** For every endpoint with an ID, another user gets the same answer as for an ID that does not exist. Also check that the owner's data did not change.
- **Login and sessions.** Codes and sessions that are wrong, expired, used or ended are refused. Also test what must keep working, such as the session on another device.
- **Limits.** Test both sides of the boundary: 4 wrong guesses are allowed, 5 are not.
- **Failures.** Test what is not saved, sent or deleted when a step fails.
- **Races.** Use real parallel connections wherever we rely on a lock.
- **Jobs.** Running a job twice gives the same result as running it once.
- **Streams.** Check the order of parsed events, the single end or error, and reconnecting without lost or repeated events.
- **Agents.** Test routing, limits, malformed output and the user's access inside tools, with a scripted fake model. Never check the wording of a model. That belongs in the evaluation.
- **Client errors.** The user sees why something failed, keeps what they typed where that helps, and can try again.
- **Destructive actions.** Nothing happens before the user confirms.

## How to write it

- Name the behavior, not the function: `test_code_works_only_once`, not `test_log_in`.
- Test one behavior. Parametrize cases that share it. Avoid conditions in a test.
- Write expected values as literals taken from the requirement. If the requirement is not written down, ask or say so.
- Check the outcome: the response, the stored data, the email or the screen. A refactoring that keeps the behavior must not break the test.
- Verify a call on a mock only for effects that leave the system, for something that must not happen, or for an order that matters, such as committing before sending an email.
- Do not sleep to wait for something. Move stored times, or wait for the visible result.
- Leave no state behind. A test passes alone and in any order.

In the client:

- Find elements by role, label or text.
- Open the app with `openApp` and replace the network with `stubApi` from `tests/support/`. Do not mock our own modules, hooks or components.
- An open dialog hides the rest of the page from role queries. Wait until it closes before you check that something behind it is gone.

## What to replace

| Dependency             | In tests                                                                        |
| ---------------------- | ------------------------------------------------------------------------------- |
| Our own code           | Real. Backend unit tests mock the services or Protocols next to the tested code |
| Postgres, Redis and S3 | Real, in integration tests. SeaweedFS stands in for S3                          |
| Email                  | A mock or recorder at the `Mailer` port, plus a real delivery to Mailpit        |
| Models                 | LangChain's fake chat models and fixed vectors                                  |
| The API, in the client | `fetch` is stubbed. TanStack Query and Router are real                          |

If a unit test needs many mocks before it can say anything, write an integration test instead.

## Prove that it works

A test that has never failed proves nothing.

1. Put the mistake from question 2 into the source.
2. Run the test and see it fail for that reason.
3. Restore the source and see it pass.

For a bug, write the failing test first, then fix the bug. If the test does not fail, it checks the wrong thing, or something else already protects the behavior. Change it or drop it.

Never weaken, skip or delete a test to make a run pass.

## Changing and removing tests

- If a refactoring breaks a test but the behavior is the same, rewrite the test against the outcome.
- Remove a test that fails the questions at the top. It needs no replacement.
- Before you remove a test about login, ownership, data loss or running twice, name the test that still catches the same mistake. If there is none, rewrite it instead.
- Do not aim for a coverage number. Use coverage only to find code that nobody thought about.

## Further reading

- [Software Engineering at Google, chapter 12](https://abseil.io/resources/swe-book/html/ch12.html) on testing behavior, and [chapter 13](https://abseil.io/resources/swe-book/html/ch13.html) on mocks
- [When to mock](https://enterprisecraftsmanship.com/posts/when-to-mock/) by Vladimir Khorikov
- [The Practical Test Pyramid](https://martinfowler.com/articles/practical-test-pyramid.html)
- [Testing implementation details](https://kentcdodds.com/blog/testing-implementation-details) and [how to know what to test](https://kentcdodds.com/blog/how-to-know-what-to-test) by Kent C. Dodds
- [Testing Library, guiding principles](https://testing-library.com/docs/guiding-principles/)
- OWASP on [sessions](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) and [access to objects by ID](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization)
