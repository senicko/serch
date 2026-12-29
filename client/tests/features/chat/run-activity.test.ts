import type { AGUIEvent, ToolCallResultEvent } from "@ag-ui/core";
import { expect, test } from "vitest";

import {
  getRunActivity,
  groupParallelCalls,
  splitAnswer,
  type ResearcherStep,
} from "@/features/chat/run-activity";
import { listRunEvents } from "@/integrations/api/runs/requests";

import { stubApi } from "../../support/api";
import {
  answerEvents,
  getLastText,
  readRecordedEvents,
} from "../../support/run-events";

/** Sends events through the real AG-UI client and returns what the page would show. */
async function receiveActivity(events: AGUIEvent[]) {
  stubApi({ "GET /runs/run/events": () => answerEvents(events) });

  const activity = getRunActivity(await listRunEvents("chat", "run"));
  const { steps, answer } = splitAnswer(activity.steps);
  const researchers = steps.filter(
    (step): step is ResearcherStep => step.type === "researcher"
  );

  return { ...activity, steps, answer, researchers };
}

const findResearcherStarts = (events: AGUIEvent[]) =>
  events.filter((event) => event.type === "SUBAGENT_STARTED");

/** The events of a researcher that starts, with its question as the ID of the tool call. */
const startResearcher = (question: string, parentMessageId: string) => [
  {
    type: "TOOL_CALL_START",
    toolCallId: question,
    toolCallName: "research",
    parentMessageId,
  },
  { type: "TOOL_CALL_END", toolCallId: question },
  {
    type: "SUBAGENT_STARTED",
    subagentRunId: `researcher-${question}`,
    name: "researcher",
    description: question,
    parentToolCallId: question,
  },
];

/** The events of a tool call from its start to its result. */
const callTool = (toolCallId: string, parentMessageId: string) => [
  {
    type: "TOOL_CALL_START",
    toolCallId,
    toolCallName: "read_document",
    parentMessageId,
  },
  { type: "TOOL_CALL_END", toolCallId },
  {
    type: "TOOL_CALL_RESULT",
    messageId: `result-${toolCallId}`,
    toolCallId,
    content: "Text",
    role: "tool",
  },
];

test("each researcher is shown once, with its own steps and finding", async () => {
  const events = readRecordedEvents("research");

  const { status, steps, researchers, answer } = await receiveActivity(events);

  expect(status).toBe("completed");
  expect(answer?.text).toBe(getLastText(events));
  expect(steps).not.toContainEqual(
    expect.objectContaining({ type: "tool-call", name: "research" })
  );
  expect(
    researchers.map((researcher) => ({
      question: researcher.question,
      status: researcher.status,
      finding: splitAnswer(researcher.steps).answer?.text,
    }))
  ).toEqual(
    findResearcherStarts(events).map(({ description, subagentRunId }) => ({
      question: description,
      status: "done",
      finding: getLastText(events, subagentRunId),
    }))
  );
});

test("only calls of one message are grouped, also after a crash", async () => {
  const events = readRecordedEvents("research");

  const { steps } = await receiveActivity([
    ...events.slice(0, 1),
    ...startResearcher("A", "first"),
    ...startResearcher("B", "first"),
    ...callTool("C", "first"),
    {
      type: "SUBAGENT_ERROR",
      subagentRunId: "researcher-B",
      message: "Stopped before it finished.",
      code: "stopped",
    },
    { ...startResearcher("B", "first")[2], subagentRunId: "second-attempt" },
    { type: "SUBAGENT_FINISHED", subagentRunId: "researcher-A" },
    { type: "SUBAGENT_FINISHED", subagentRunId: "second-attempt" },
    ...startResearcher("D", "second"),
    { type: "SUBAGENT_FINISHED", subagentRunId: "researcher-D" },
    ...callTool("E", "third"),
    ...callTool("F", "fourth"),
    ...callTool("G", "fourth"),
    ...events.slice(-1),
  ] as AGUIEvent[]);

  expect(
    groupParallelCalls(steps).map((step) =>
      step.type === "call-group" ? step.calls.map(({ id }) => id) : step.id
    )
  ).toEqual([["A", "B", "C"], ["D"], "E", ["F", "G"]]);
});

test("a researcher that goes on after a crash is shown once and keeps its earlier steps", async () => {
  const events = readRecordedEvents("research");
  const toolCallResult = events.findIndex(
    (event) => event.type === "TOOL_CALL_RESULT" && event.subagentRunId
  );
  const { subagentRunId } = events[toolCallResult] as ToolCallResultEvent;
  const firstStart = findResearcherStarts(events).find(
    (event) => event.subagentRunId === subagentRunId
  );

  const eventsOfSecondAttempt = JSON.parse(
    JSON.stringify(events.slice(toolCallResult + 1)).replaceAll(
      `"${subagentRunId}"`,
      '"second-attempt"'
    )
  ) as AGUIEvent[];

  const { researchers } = await receiveActivity([
    ...events.slice(0, toolCallResult + 1),
    {
      type: "SUBAGENT_ERROR",
      subagentRunId,
      message: "Stopped before it finished.",
      code: "stopped",
    },
    { ...firstStart, subagentRunId: "second-attempt" },
    ...eventsOfSecondAttempt,
  ] as AGUIEvent[]);

  expect(researchers).toHaveLength(findResearcherStarts(events).length);

  const continued = researchers.find(
    (researcher) => researcher.subagentRunId === "second-attempt"
  );

  expect(continued?.status).toBe("done");
  expect(continued?.steps).toContainEqual(
    expect.objectContaining({ type: "tool-call", status: "done" })
  );
  expect(splitAnswer(continued?.steps ?? []).answer?.text).toBe(
    getLastText(events, subagentRunId)
  );
});

test("a discarded text disappears", async () => {
  const events = readRecordedEvents("retried");
  const discarded = events.find(
    (event) => event.metadata?.["serch.discarded"] === true
  );

  const { steps, answer } = await receiveActivity(events);

  expect(discarded).toMatchObject({ type: "TEXT_MESSAGE_END" });
  expect(steps.filter(({ type }) => type === "text")).toEqual([]);
  expect(answer?.text).toBe(getLastText(events));
});

test("a text before a tool call is a step and not the answer", async () => {
  const events = readRecordedEvents("failed");
  const toolCallStart = events.findIndex(
    ({ type }) => type === "TOOL_CALL_START"
  );
  const toolCallResult = events.findIndex(
    ({ type }) => type === "TOOL_CALL_RESULT"
  );

  const { steps, answer } = await receiveActivity([
    ...events.slice(0, toolCallStart),
    { type: "TEXT_MESSAGE_START", messageId: "note", role: "assistant" },
    { type: "TEXT_MESSAGE_CONTENT", messageId: "note", delta: "I will look." },
    { type: "TEXT_MESSAGE_END", messageId: "note" },
    ...events.slice(toolCallStart, toolCallResult + 1),
    ...events.slice(-1),
  ] as AGUIEvent[]);

  expect(steps).toContainEqual(
    expect.objectContaining({ type: "text", text: "I will look." })
  );
  expect(answer).toBeUndefined();
});

test("a tool call without a result does not keep running after the run was cancelled", async () => {
  const events = readRecordedEvents("failed");
  const toolCallEnd = events.findIndex(({ type }) => type === "TOOL_CALL_END");

  const { status, steps } = await receiveActivity([
    ...events.slice(0, toolCallEnd + 1),
    ...readRecordedEvents("cancelled").slice(-1),
  ]);

  expect(status).toBe("cancelled");
  expect(steps.at(-1)).toMatchObject({ type: "tool-call", status: "stopped" });
});

test("a researcher that was stopped with the run does not look failed", async () => {
  const { researchers } = await receiveActivity(
    readRecordedEvents("cancelled")
  );

  expect(researchers).toMatchObject([{ status: "stopped" }]);
});

test("a failed tool call keeps its reason, and a failed run its code", async () => {
  const { status, errorCode, steps } = await receiveActivity(
    readRecordedEvents("failed")
  );

  expect(status).toBe("failed");
  expect(errorCode).toBe("run-timed-out");
  expect(steps).toContainEqual(
    expect.objectContaining({
      type: "tool-call",
      status: "failed",
      result: expect.stringContaining("Mars"),
    })
  );
});
