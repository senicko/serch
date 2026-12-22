import { useMutation } from "@tanstack/react-query";

import { requestCode } from "@/features/auth/api";
import { usePendingLogin } from "@/features/auth/store/use-pending-login";

/** Sends a login code to an address and waits for it to be entered. */
export function useRequestCode() {
  const codeSent = usePendingLogin((state) => state.codeSent);

  return useMutation({
    mutationFn: requestCode,
    onSuccess: (loginId, email) => codeSent(email, loginId),
  });
}
