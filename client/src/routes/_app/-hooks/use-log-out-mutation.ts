import { useMutation, useQueryClient } from "@tanstack/react-query";

import { logOut } from "@/integrations/api/auth/requests";
import { replaceCurrentUser } from "@/integrations/api/auth/queries";

/** Ends the session and forgets the user. */
export function useLogOutMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: logOut,
    onSuccess: () => replaceCurrentUser(queryClient, null),
  });
}
