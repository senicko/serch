import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";

import { logIn } from "@/integrations/api/auth/requests";
import { replaceCurrentUser } from "@/integrations/api/auth/queries";
import { usePendingLoginStore } from "../-store/use-pending-login-store";

/** Exchanges a code for a session and opens the app. */
export function useLogInMutation(loginId: string) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const clearPendingLogin = usePendingLoginStore(
    (state) => state.clearPendingLogin
  );

  return useMutation({
    mutationFn: (code: string) => logIn(loginId, code),
    onSuccess: async (user) => {
      await replaceCurrentUser(queryClient, user);
      await navigate({ to: "/", replace: true });

      clearPendingLogin();
    },
  });
}
