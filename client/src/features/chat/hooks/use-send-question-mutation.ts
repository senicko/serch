import { useMutation, useQueryClient } from "@tanstack/react-query";

import { runsQueryOptions } from "@/integrations/api/runs/queries";

/** Sends a question with the function from `useRunConnection`. */
export function useSendQuestionMutation(
  chatId: string,
  startRun: (question: string) => Promise<void>
) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: startRun,
    // A list that is already loading would arrive without the new run and hide it.
    onMutate: () => queryClient.cancelQueries(runsQueryOptions(chatId)),
  });
}
