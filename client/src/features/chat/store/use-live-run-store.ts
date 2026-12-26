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
  /** Null until the open chat follows a run. An ended run stays until another one replaces it. */
  liveRun: LiveRun | null;
  /** Shows a run from its first event, replacing an earlier one. */
  setLiveRun(runId: string): void;
  /** Shows more events of a run if it is still the live one. */
  addEvents(runId: string, events: AGUIEvent[]): void;
  /** Notes that no more events will arrive for a run if it is still the live one. */
  markDisconnected(runId: string): void;
  /** Forgets the run. */
  clearLiveRun(): void;
}

/** The run whose events the open chat receives. */
export const useLiveRunStore = create<LiveRunState>()((set) => {
  const updateLiveRun = (runId: string, update: (run: LiveRun) => LiveRun) =>
    set(({ liveRun }) =>
      liveRun?.runId === runId ? { liveRun: update(liveRun) } : {}
    );

  return {
    liveRun: null,
    setLiveRun: (runId) =>
      set({
        liveRun: { runId, activity: QUEUED_ACTIVITY, isDisconnected: false },
      }),
    addEvents: (runId, events) =>
      updateLiveRun(runId, (run) => ({
        ...run,
        activity: events.reduce(reduceRunEvent, run.activity),
      })),
    markDisconnected: (runId) =>
      updateLiveRun(runId, (run) => ({ ...run, isDisconnected: true })),
    clearLiveRun: () => set({ liveRun: null }),
  };
});
