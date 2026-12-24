import type { AGUIEvent } from "@ag-ui/core";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, test } from "vitest";

import type { Run } from "@/integrations/api/runs/requests";

import { answerAccepted, answerJson, answerProblem } from "../../support/api";
import { openApp } from "../../support/app";
import {
  answerEvents,
  createEventStream,
  mergeDeltas,
  readRecordedEvents,
} from "../../support/run-events";
import { stubWorkspaceApi } from "../../support/workspace";

const RESEARCH = readRecordedEvents("research");
const CANCELLED = readRecordedEvents("cancelled");
const ANSWER = "They differ in one way.";

/** A short answer without Markdown, so that it can be found as text. */
const ANSWER_EVENTS: AGUIEvent[] = [
  { type: "TEXT_MESSAGE_START", messageId: "answer", role: "assistant" },
  { type: "TEXT_MESSAGE_CONTENT", messageId: "answer", delta: "They differ " },
  { type: "TEXT_MESSAGE_CONTENT", messageId: "answer", delta: "in one way." },
  { type: "TEXT_MESSAGE_END", messageId: "answer" },
] as AGUIEvent[];

/** The research up to the point where the first researcher works. */
const RESEARCH_START = RESEARCH.slice(
  0,
  RESEARCH.findIndex(({ type }) => type === "SUBAGENT_STARTED") + 1
);

/** The rest of the research with a simpler answer. */
const RESEARCH_END = [
  ...RESEARCH.slice(
    RESEARCH_START.length,
    RESEARCH.findLastIndex(({ type }) => type === "TEXT_MESSAGE_START")
  ),
  ...ANSWER_EVENTS,
  ...RESEARCH.slice(-1),
];

const createRun = (run: Partial<Run>): Run => ({
  id: "run",
  status: "completed",
  error_code: null,
  created_at: "2026-12-24T12:00:00+00:00",
  messages: [{ id: "question", role: "user", content: "How do they differ?" }],
  ...run,
});

/** Opens a chat with the given runs. A new question is answered by `stream`. */
function openChat(runs: Run[] = []) {
  const { answers, requests } = stubWorkspaceApi();
  const stream = createEventStream();

  answers["GET /chats/baselines/runs"] = () => answerJson({ runs });
  answers["POST /chats/baselines/runs"] = stream.answer;

  const { user } = openApp("/chats/baselines");

  return {
    user,
    answers,
    stream,
    countRequests: (route: string) =>
      requests.filter((request) => request.route === route).length,
    getRequest: (route: string) => {
      const request = requests.find((sent) => sent.route === route);

      if (!request) {
        throw new Error(`The app has not sent ${route}.`);
      }

      return request;
    },
    findQuestionInput: () =>
      screen.findByRole<HTMLTextAreaElement>("textbox", { name: "Question" }),
  };
}

test("an answer is watched live and stays in place when it is complete", async () => {
  const { user, answers, stream, findQuestionInput } = openChat();
  const input = await findQuestionInput();

  // The stored runs do not load again, so only the received events can fill the page.
  answers["GET /chats/baselines/runs"] = () => new Promise(() => {});
  await user.type(input, "How do they differ?{Enter}");

  expect(await screen.findByText("Starting")).toBeTruthy();
  expect(input.value).toBe("");

  stream.send(RESEARCH_START);
  expect(
    await screen.findByRole("button", { name: /^Researching:/ })
  ).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "Thought" }));

  stream.send(RESEARCH_END);
  stream.close();

  expect(await screen.findByRole("button", { name: "Steps" })).toBeTruthy();
  expect(screen.getAllByText(ANSWER)).toHaveLength(1);
  expect(
    screen
      .getByRole("button", { name: "Thought" })
      .getAttribute("aria-expanded")
  ).toBe("true");
  expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
});

test("Shift+Enter and Enter of an input method do not send", async () => {
  const { user, stream, getRequest, findQuestionInput } = openChat();
  const input = await findQuestionInput();

  await user.type(input, "One{Shift>}{Enter}{/Shift}Two");
  fireEvent.keyDown(input, { key: "Enter", isComposing: true });
  await user.type(input, " Three{Enter}");
  stream.send(RESEARCH.slice(0, 1));

  expect(getRequest("POST /chats/baselines/runs").body).toMatchObject({
    messages: [{ role: "user", content: "One\nTwo Three" }],
  });
});

test("a run in progress is followed after the page is opened again", async () => {
  const stream = createEventStream();
  const { answers } = openChat([createRun({ status: "running" })]);

  answers["GET /runs/run/events"] = stream.answer;
  stream.send([...RESEARCH_START, ...ANSWER_EVENTS]);

  expect(await screen.findByText(ANSWER)).toBeTruthy();
  expect(screen.getByRole("button", { name: "Cancel" })).toBeTruthy();
});

test.each([
  { state: "goes on", repeated: [...RESEARCH_START, ...ANSWER_EVENTS] },
  {
    state: "has ended",
    repeated: mergeDeltas([...RESEARCH_START, ...RESEARCH_END]),
  },
])(
  "a text that comes again after a lost connection is shown once if the run $state",
  async ({ repeated }) => {
    const { user, answers, stream, getRequest, findQuestionInput } = openChat();
    const nextStream = createEventStream();

    await user.type(await findQuestionInput(), "How do they differ?{Enter}");
    stream.send([...RESEARCH_START, ...ANSWER_EVENTS.slice(0, 2)]);
    await screen.findByText("They differ");

    const { body } = getRequest("POST /chats/baselines/runs");
    const { runId } = body as { runId: string };

    // The stored runs do not load again, so only the received events can fill the page.
    answers["GET /chats/baselines/runs"] = () => new Promise(() => {});
    answers[`GET /runs/${runId}/events`] = nextStream.answer;
    nextStream.send(repeated);
    stream.fail();

    expect(await screen.findByText(ANSWER)).toBeTruthy();
  }
);

test("a run is cancelled only when the user asks for it", async () => {
  const stream = createEventStream();
  const { user, answers, countRequests } = openChat([
    createRun({ status: "running" }),
  ]);

  answers["GET /runs/run/events"] = stream.answer;
  answers["POST /runs/run/cancel"] = answerAccepted;
  stream.send(CANCELLED.slice(0, -1));

  await user.click(await screen.findByRole("button", { name: "Cancel" }));
  expect(
    await screen.findByRole("button", { name: "Cancelling…" })
  ).toBeTruthy();
  expect(countRequests("POST /runs/run/cancel")).toBe(1);

  answers["GET /chats/baselines/runs"] = () =>
    answerJson({ runs: [createRun({ status: "cancelled" })] });
  stream.send(CANCELLED.slice(-1));
  stream.close();

  expect(await screen.findByText("You cancelled this answer.")).toBeTruthy();
  expect(screen.queryByText("Working")).toBeNull();
});

test("leaving the chat closes the connection and does not cancel the run", async () => {
  const stream = createEventStream();
  const { user, answers, getRequest, countRequests } = openChat([
    createRun({ status: "running" }),
  ]);

  answers["GET /runs/run/events"] = stream.answer;
  stream.send(RESEARCH_START);
  await screen.findByRole("button", { name: /^Researching:/ });

  await user.click(screen.getByRole("link", { name: "Embeddings" }));
  await screen.findByRole("heading", { name: "Embeddings" });

  expect(getRequest("GET /runs/run/events").signal?.aborted).toBe(true);
  expect(countRequests("POST /runs/run/cancel")).toBe(0);
});

test("a refused question stays in the box with the reason", async () => {
  const { user, answers, findQuestionInput } = openChat();
  const input = await findQuestionInput();

  answers["POST /chats/baselines/runs"] = () =>
    answerProblem("about:blank", 422, "Shorten the question.");
  await user.type(input, "How do they differ?{Enter}");

  expect(await screen.findByText("Shorten the question.")).toBeTruthy();
  expect(input.value).toBe("How do they differ?");
});

test("a run started in another tab is followed, and the own question is kept", async () => {
  const { user, answers, findQuestionInput } = openChat();
  const input = await findQuestionInput();
  const stream = createEventStream();
  const otherRun = createRun({
    status: "running",
    messages: [{ id: "other", role: "user", content: "Asked in another tab" }],
  });

  answers["GET /chats/baselines/runs"] = () => answerJson({ runs: [otherRun] });
  answers["GET /runs/run/events"] = stream.answer;
  answers["POST /chats/baselines/runs"] = () =>
    answerProblem(
      "/problems/chat-has-active-run",
      409,
      "Another question is being answered."
    );
  stream.send([...RESEARCH_START, ...ANSWER_EVENTS]);
  await user.type(input, "My question{Enter}");

  expect(await screen.findByText("Asked in another tab")).toBeTruthy();
  expect(await screen.findByText(ANSWER)).toBeTruthy();
  expect(screen.getByText("Another question is being answered.")).toBeTruthy();
  expect(input.value).toBe("My question");
});

test("an old answer shows at once, and its steps load when they are opened", async () => {
  const { user, answers, countRequests } = openChat([
    createRun({
      messages: [
        { id: "question", role: "user", content: "How do they differ?" },
        { id: "answer", role: "assistant", content: ANSWER },
      ],
    }),
  ]);

  answers["GET /runs/run/events"] = () => answerEvents(RESEARCH);

  expect(await screen.findByText(ANSWER)).toBeTruthy();
  expect(countRequests("GET /runs/run/events")).toBe(0);

  await user.click(screen.getByRole("button", { name: "Steps" }));
  await waitFor(() =>
    expect(
      screen.getAllByRole("button", { name: /^Researched:/ }).length
    ).toBeGreaterThan(0)
  );
  // The stored answer is not joined by the one from the events.
  expect(screen.getAllByText(ANSWER)).toHaveLength(1);
});
