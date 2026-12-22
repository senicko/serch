import { useMutation, useQueryClient } from "@tanstack/react-query";

import { logOut } from "@/features/auth/api";
import { changeUser } from "@/features/auth/queries";

/** Ends the session and forgets the user. */
export function useLogOut() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: logOut,
    onSuccess: () => changeUser(queryClient, null),
  });
}
