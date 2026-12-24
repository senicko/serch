import {
  AGUIError,
  EventType,
  HttpAgent,
  runHttpRequest,
  transformHttpEventStream,
  type AGUIEvent,
  type AgentSubscriber,
} from "@ag-ui/client";

import { API_ORIGIN, isClientError } from "@/integrations/api";
import { fetchFromApi } from "@/integrations/api/http-api";

const MAX_RECONNECT_TRIES = 10;
const FIRST_RECONNECT_DELAY_MS = 500;
const MAX_RECONNECT_DELAY_MS = 8000;

interface RunAgentConfig {
  chatId: string;
  /** The ID of an existing run, or a new UUID for a run to start. */
  runId: string;
}

/**
 * Receives the events of a run in order.
 * After a lost connection they all come again, beginning with another `RUN_STARTED`.
 */
export type RunEventHandler = (event: AGUIEvent) => void;

/**
 * Connects to one run and reads its events until the run ends.
 *
 * A lost connection is opened again. Every connection receives all events from the first one,
 * because the server joins the pieces of a text once the run has ended.
 */
export class RunAgent extends HttpAgent {
  readonly runId: string;
  /** Whether `disconnect` was called. */
  isDisconnected = false;
  /** Whether the server knows the run, so that its events can be read again. */
  private isAccepted = false;

  constructor({ chatId, runId }: RunAgentConfig) {
    super({ url: `${API_ORIGIN}/chats/${chatId}/runs`, threadId: chatId });

    this.runId = runId;
  }

  /**
   * Starts the run with a question and follows it. Resolves with all events after the last one,
   * or early after `disconnect`. Rejects with ApiError if the server refuses the question, and if
   * the connection stays lost.
   *
   * @param onAccepted Called once the server has saved the question.
   */
  async start(
    question: string,
    onAccepted: () => void,
    onEvent: RunEventHandler
  ): Promise<AGUIEvent[]> {
    this.messages = [
      { id: crypto.randomUUID(), role: "user", content: question },
    ];
    this.fetch = async (url, options) => {
      const response = await fetchFromApi(url, options);

      this.isAccepted = true;
      onAccepted();

      return response;
    };

    return this.readUntilEnd(
      (subscriber) => this.runAgent({ runId: this.runId }, subscriber),
      onEvent
    );
  }

  /**
   * Follows an existing run from its first event. Resolves with all events after the last one, or
   * early after `disconnect`. Rejects if the server does not know the run or the connection stays
   * lost.
   */
  async follow(onEvent?: RunEventHandler): Promise<AGUIEvent[]> {
    this.isAccepted = true;

    return this.readUntilEnd(
      (subscriber) => this.reconnect(subscriber),
      onEvent
    );
  }

  /** Closes the connection. The run goes on. */
  disconnect(): void {
    this.isDisconnected = true;
    // Detaching first keeps the library from reporting the closed connection as a failed run.
    void this.detachActiveRun();
    this.abortRun();
  }

  /** Opens the events of the run. The library calls this in `connectAgent`. */
  protected override connect() {
    return transformHttpEventStream(
      runHttpRequest(() =>
        fetchFromApi(`${API_ORIGIN}/runs/${this.runId}/events`, {
          method: "GET",
          signal: this.abortController.signal,
        })
      )
    );
  }

  private reconnect(subscriber: AgentSubscriber) {
    // The library would add the events that come again to the messages it already has.
    this.messages = [];

    return this.connectAgent({ runId: this.runId }, subscriber);
  }

  /**
   * Reads a connection, then new ones until one of them reaches the end of the run.
   *
   * @param failedTries How many connections in a row have not received anything.
   */
  private async readUntilEnd(
    open: (subscriber: AgentSubscriber) => Promise<unknown>,
    onEvent?: RunEventHandler,
    failedTries = 0
  ): Promise<AGUIEvent[]> {
    const events: AGUIEvent[] = [];
    let error: unknown = new Error("The events stopped before the end.");

    try {
      await open({
        onEvent: ({ event }) => {
          events.push(event as AGUIEvent);
          onEvent?.(event as AGUIEvent);
        },
      });
    } catch (reason) {
      error = reason;
    }

    if (this.isDisconnected || isLastEvent(events.at(-1))) {
      return events;
    }

    const tries = events.length > 0 ? 0 : failedTries;

    if (!this.canReconnect(error) || tries === MAX_RECONNECT_TRIES) {
      throw error;
    }

    await waitBeforeReconnect(tries);

    return this.isDisconnected
      ? events
      : this.readUntilEnd(
          (subscriber) => this.reconnect(subscriber),
          onEvent,
          tries + 1
        );
  }

  /** Whether another try can help. The library reports events that break the protocol as AGUIError. */
  private canReconnect(error: unknown) {
    return (
      this.isAccepted && !isClientError(error) && !(error instanceof AGUIError)
    );
  }
}

function isLastEvent(event: AGUIEvent | undefined) {
  return (
    event?.type === EventType.RUN_FINISHED ||
    event?.type === EventType.RUN_ERROR
  );
}

function waitBeforeReconnect(failedTries: number) {
  const delay = Math.min(
    FIRST_RECONNECT_DELAY_MS * 2 ** failedTries,
    MAX_RECONNECT_DELAY_MS
  );

  return new Promise((resolve) => setTimeout(resolve, delay));
}
