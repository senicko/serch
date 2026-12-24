import type { RunStatus } from "@/integrations/api/runs/requests";

import { useLiveRunStore } from "../store/use-live-run-store";

const ANNOUNCEMENTS: Record<RunStatus, string> = {
  queued: "Working on the answer.",
  running: "Working on the answer.",
  completed: "The answer is ready.",
  interrupted: "The answer needs your input.",
  cancelled: "The answer was cancelled.",
  failed: "The answer failed.",
};

/** Tells screen readers when an answer starts and ends, without reading every piece of it. */
export function RunAnnouncement() {
  const status = useLiveRunStore((state) => state.liveRun?.activity.status);

  return (
    <p role="status" className="sr-only">
      {status && ANNOUNCEMENTS[status]}
    </p>
  );
}
