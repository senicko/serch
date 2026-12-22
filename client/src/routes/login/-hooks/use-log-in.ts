import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";

import { logIn } from "@/features/auth/api";
import { changeUser } from "@/features/auth/queries";
import { usePendingLogin } from "@/features/auth/store/use-pending-login";

/** Exchanges a code for a session and opens the app. */
export function useLogIn(loginId: string) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const clear = usePendingLogin((state) => state.clear);

  return useMutation({
    mutationFn: (code: string) => logIn(loginId, code),
    onSuccess: async (user) => {
      await changeUser(queryClient, user);
      await navigate({ to: "/", replace: true });

      clear();
    },
  });
}
