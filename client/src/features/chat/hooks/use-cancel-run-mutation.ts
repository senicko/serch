import { useMutation } from "@tanstack/react-query";

import { cancelRun } from "@/integrations/api/runs/requests";

/** Asks the server to end a run, without waiting until it has ended. */
export function useCancelRunMutation() {
  return useMutation({ mutationFn: cancelRun });
}
