import { EventType, type AGUIEvent } from "@ag-ui/core";
import type { QueryClient } from "@tanstack/react-query";

import type { RunAgent, RunEventHandler } from "@/integrations/agent/run-agent";
import {
  runEventsQueryOptions,
  runsQueryOptions,
} from "@/integrations/api/runs/queries";
import type { Run } from "@/integrations/api/runs/requests";

import { getRunActivity, splitAnswer } from "./run-activity";
import { useLiveRunStore } from "./store/use-live-run-store";

/** How long events are collected before they are shown together. */
const SHOW_EVENTS_MS = 50;

/**
 * How long the first events of a connection are collected. A connection begins with everything
 * that has happened so far, which should replace what is shown at once and not grow again.
 */
const SHOW_FIRST_EVENTS_MS = 300;

/**
 * Reads the events of a run into the live run store, a few at a time.
 *
 * When the run ends, its result goes into the query cache, so that the page can change from the
 * live run to the stored one without a gap. The runs of the chat are loaded again in any case.
 *
 * @param readEvents Starts reading and resolves with all events after the last one. Its error is
 * passed on.
 */
export async function receiveRun(
  queryClient: QueryClient,
  chatId: string,
  agent: RunAgent,
  readEvents: (onEvent: RunEventHandler) => Promise<AGUIEvent[]>
): Promise<void> {
  const { addEvents, markDisconnected } = useLiveRunStore.getState();
  let newEvents: AGUIEvent[] = [];
  let timeout: ReturnType<typeof setTimeout> | undefined;

  const showEvents = () => {
    clearTimeout(timeout);
    timeout = undefined;
    addEvents(agent.runId, newEvents);
    newEvents = [];
  };

  try {
    const events = await readEvents((event) => {
      newEvents.push(event);
      timeout ??= setTimeout(
        showEvents,
        event.type === EventType.RUN_STARTED
          ? SHOW_FIRST_EVENTS_MS
          : SHOW_EVENTS_MS
      );
    });

    if (!agent.isDisconnected) {
      showEvents();
      storeEndedRun(queryClient, chatId, agent.runId, events);
    }
  } catch (error) {
    showEvents();
    markDisconnected(agent.runId);

    throw error;
  } finally {
    clearTimeout(timeout);
    void queryClient.invalidateQueries(runsQueryOptions(chatId));
  }
}

/**
 * Adds a run that the server has just accepted to the cached runs of its chat.
 * A list that is loading is dropped, because it may have been read before the run was saved.
 */
export function addQueuedRun(
  queryClient: QueryClient,
  chatId: string,
  runId: string,
  question: string
) {
  const run: Run = {
    id: runId,
    status: "queued",
    error_code: null,
    created_at: new Date().toISOString(),
    messages: [{ id: runId, role: "user", content: question }],
  };

  void queryClient.cancelQueries(runsQueryOptions(chatId));
  queryClient.setQueryData(runsQueryOptions(chatId).queryKey, (runs = []) => [
    ...runs.filter(({ id }) => id !== runId),
    run,
  ]);
}

/** Caches an ended run and its events the way the server stores them. */
function storeEndedRun(
  queryClient: QueryClient,
  chatId: string,
  runId: string,
  events: AGUIEvent[]
) {
  const { status, errorCode, steps } = getRunActivity(events);
  const { answer } = splitAnswer(steps);

  const endRun = (run: Run): Run => ({
    ...run,
    status,
    error_code: errorCode ?? null,
    messages: [
      ...run.messages.filter(({ role }) => role === "user"),
      ...(status === "completed" && answer
        ? [{ id: answer.id, role: "assistant" as const, content: answer.text }]
        : []),
    ],
  });

  queryClient.setQueryData(
    runEventsQueryOptions(chatId, runId).queryKey,
    events
  );
  queryClient.setQueryData(runsQueryOptions(chatId).queryKey, (runs) =>
    runs?.map((run) => (run.id === runId ? endRun(run) : run))
  );
}
