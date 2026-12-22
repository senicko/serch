import { useMutation } from "@tanstack/react-query";

import { requestLoginCode } from "@/features/auth/api";
import { usePendingLoginStore } from "../-store/use-pending-login-store";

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
