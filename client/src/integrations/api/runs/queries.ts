import { queryOptions } from "@tanstack/react-query";

import { listRunEvents, listRuns } from "./requests";

export const runKeys = {
  chat: (chatId: string) => ["runs", chatId] as const,
  list: (chatId: string) => ["runs", chatId, "list"] as const,
  events: (chatId: string, runId: string) =>
    ["runs", chatId, "events", runId] as const,
};

export function runsQueryOptions(chatId: string) {
  return queryOptions({
    queryKey: runKeys.list(chatId),
    queryFn: () => listRuns(chatId),
  });
}

/** The events of a run that has ended. They never change, so they are loaded only once. */
export function runEventsQueryOptions(chatId: string, runId: string) {
  return queryOptions({
    queryKey: runKeys.events(chatId, runId),
    queryFn: () => listRunEvents(chatId, runId),
    staleTime: "static",
    // RunAgent already opens a lost connection again.
    retry: false,
  });
}
