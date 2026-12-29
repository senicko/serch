import type { AGUIEvent } from "@ag-ui/core";
import { create } from "zustand";

import {
  QUEUED_ACTIVITY,
  reduceRunEvent,
  type RunActivity,
} from "../run-activity";

interface LiveRun {
  runId: string;
  activity: RunActivity;
  /** Whether the connection to the run was lost for good. */
  isDisconnected: boolean;
}

interface LiveRunState {
  /** The run that each visible chat followed last, by the ID of the chat. */
  liveRuns: Partial<Record<string, LiveRun>>;
  /** Shows a run of a chat from its first event, replacing an earlier one. */
  setLiveRun(chatId: string, runId: string): void;
  /** Shows more events of a run if it is still the live one of its chat. */
  addEvents(chatId: string, runId: string, events: AGUIEvent[]): void;
  /** Notes that no more events will arrive for a run if it is still the live one of its chat. */
  markDisconnected(chatId: string, runId: string): void;
  /** Forgets the live run of a chat. */
  clearLiveRun(chatId: string): void;
}

/** The runs whose events the visible chats receive. */
export const useLiveRunStore = create<LiveRunState>()((set) => {
  const updateLiveRun = (
    chatId: string,
    runId: string,
    update: (run: LiveRun) => LiveRun
  ) =>
    set(({ liveRuns }) => {
      const liveRun = liveRuns[chatId];

      return liveRun?.runId === runId
        ? { liveRuns: { ...liveRuns, [chatId]: update(liveRun) } }
        : {};
    });

  return {
    liveRuns: {},
    setLiveRun: (chatId, runId) =>
      set(({ liveRuns }) => ({
        liveRuns: {
          ...liveRuns,
          [chatId]: {
            runId,
            activity: QUEUED_ACTIVITY,
            isDisconnected: false,
          },
        },
      })),
    addEvents: (chatId, runId, events) =>
      updateLiveRun(chatId, runId, (run) => ({
        ...run,
        activity: events.reduce(reduceRunEvent, run.activity),
      })),
    markDisconnected: (chatId, runId) =>
      updateLiveRun(chatId, runId, (run) => ({ ...run, isDisconnected: true })),
    clearLiveRun: (chatId) =>
      set(({ liveRuns }) => ({
        liveRuns: { ...liveRuns, [chatId]: undefined },
      })),
  };
});
