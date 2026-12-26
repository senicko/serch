import { useMutation } from "@tanstack/react-query";

import { cancelRun } from "@/integrations/api/runs/requests";

/** Asks the server to end a run. The live run shows when that has happened. */
export function useCancelRunMutation() {
  return useMutation({ mutationFn: cancelRun });
}
