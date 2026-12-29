import type { AGUIEvent } from "@ag-ui/core";

const RECORDED_STREAMS = import.meta.glob<string>(
  "../../../recorded-streams/*.jsonl",
  { query: "?raw", import: "default", eager: true }
);

type RecordedStream = "cited" | "research" | "retried" | "cancelled" | "failed";

/** The events of a stream that the backend and the client share as an example. */
export function readRecordedEvents(name: RecordedStream): AGUIEvent[] {
  const lines = RECORDED_STREAMS[`../../../recorded-streams/${name}.jsonl`];

  if (!lines) {
    throw new Error(`There is no recorded stream called ${name}.`);
  }

  return lines
    .trim()
    .split("\n")
    .map((line) => JSON.parse(line) as AGUIEvent);
}

/** An event stream that a test sends piece by piece. */
export function createEventStream() {
  const encoder = new TextEncoder();
  let controller: ReadableStreamDefaultController<Uint8Array>;

  const body = new ReadableStream<Uint8Array>({
    start: (streamController) => {
      controller = streamController;
    },
  });

  return {
    answer: () =>
      new Response(body, { headers: { "Content-Type": "text/event-stream" } }),
    send: (events: AGUIEvent[]) => {
      for (const event of events) {
        controller.enqueue(
          encoder.encode(`data: ${JSON.stringify(event)}\n\n`)
        );
      }
    },
    /** Ends the answer like a server that has nothing more to send. */
    close: () => controller.close(),
    /** Breaks the connection. */
    fail: () => controller.error(new TypeError("network error")),
  };
}

/** Answers with all of the given events at once. */
export function answerEvents(events: AGUIEvent[]): Response {
  const stream = createEventStream();

  stream.send(events);
  stream.close();

  return stream.answer();
}

/** Joins the pieces of each text the way the server does once a run has ended. */
export function mergeDeltas(events: AGUIEvent[]): AGUIEvent[] {
  const merged: AGUIEvent[] = [];

  for (const event of events) {
    const id =
      "messageId" in event
        ? event.messageId
        : "toolCallId" in event && event.toolCallId;
    const earlier = merged.find(
      (other) =>
        other.type === event.type &&
        "delta" in other &&
        (("messageId" in other && other.messageId === id) ||
          ("toolCallId" in other && other.toolCallId === id))
    );

    if (earlier && "delta" in earlier && "delta" in event) {
      Object.assign(earlier, { delta: `${earlier.delta}${event.delta}` });
    } else {
      merged.push({ ...event });
    }
  }

  return merged;
}

/** Joins the pieces of a text message or of a model's thinking. */
export function joinText(events: AGUIEvent[], messageId: string): string {
  return events
    .map((event) =>
      "messageId" in event && event.messageId === messageId && "delta" in event
        ? event.delta
        : ""
    )
    .join("");
}

/** The last text of a researcher, or of the coordinator if there is no `subagentRunId`. */
export function getLastText(
  events: AGUIEvent[],
  subagentRunId?: string
): string {
  const start = events.findLast(
    (event) =>
      event.type === "TEXT_MESSAGE_START" &&
      event.subagentRunId === subagentRunId
  );

  if (start?.type !== "TEXT_MESSAGE_START") {
    throw new Error("The stream has no such text.");
  }

  return joinText(events, start.messageId);
}
