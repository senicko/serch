import type { AGUIEvent } from "@ag-ui/core";
import { expect, test, vi } from "vitest";

import { RunAgent } from "@/integrations/agent/run-agent";

import { answerProblem, stubApi } from "../../support/api";
import {
  answerEvents,
  createEventStream,
  mergeDeltas,
  readRecordedEvents,
} from "../../support/run-events";

const EVENTS = readRecordedEvents("research");
const HALF = Math.floor(EVENTS.length / 2);

/** Asks a question in a new run and counts the events that arrive. */
function startRun() {
  const onEvent = vi.fn<(event: AGUIEvent) => void>();
  const agent = new RunAgent({ chatId: "chat", runId: "run" });
  const ended = agent.start("How do they differ?", () => {}, onEvent);

  return { onEvent, ended };
}

test.each([
  { breakConnection: "fail", repeated: EVENTS, name: "breaks" },
  {
    breakConnection: "close",
    repeated: mergeDeltas(EVENTS),
    name: "closes and the run ends meanwhile",
  },
] as const)(
  "after a connection $name, the run is read again from its first event",
  async ({ breakConnection, repeated }) => {
    const firstStream = createEventStream();

    stubApi({
      "POST /chats/chat/runs": firstStream.answer,
      "GET /runs/run/events": () => answerEvents(repeated),
    });

    const { onEvent, ended } = startRun();

    firstStream.send(EVENTS.slice(0, HALF));
    await vi.waitFor(() => expect(onEvent).toHaveBeenCalledTimes(HALF));
    firstStream[breakConnection]();

    expect(await ended).toEqual(repeated);
  }
);

test("a question that the server did not accept is not sent again", async () => {
  const { requests } = stubApi({
    "POST /chats/chat/runs": () =>
      answerProblem("about:blank", 503, "Try again later."),
  });

  await expect(startRun().ended).rejects.toThrow("Try again later.");
  expect(requests).toHaveLength(1);
});

test("events that break the protocol are not requested again", async () => {
  const { requests } = stubApi({
    "POST /chats/chat/runs": () =>
      // The run ends while its researchers are still active.
      answerEvents([...EVENTS.slice(0, HALF), ...EVENTS.slice(-1)]),
  });

  await expect(startRun().ended).rejects.toThrow("RUN_FINISHED");
  expect(requests).toHaveLength(1);
});
