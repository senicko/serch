import { useMutation } from "@tanstack/react-query";

import { requestLoginCode } from "@/integrations/api/auth/requests";

import { usePendingLoginStore } from "../store/use-pending-login-store";

/** Sends a login code to an address and waits for it to be entered. */
export function useRequestLoginCodeMutation() {
  const setPendingLogin = usePendingLoginStore(
    (state) => state.setPendingLogin
  );

  return useMutation({
    mutationFn: requestLoginCode,
    onSuccess: (loginId, email) => setPendingLogin(email, loginId),
  });
}
