import { create } from "zustand";

interface PendingLogin {
  /** Address the code was sent to, null until one was sent. */
  email: string | null;
  /** Login the code belongs to, null until one was sent. */
  loginId: string | null;
  /** Waits for the code of a login, replacing an earlier one. */
  codeSent(email: string, loginId: string): void;
  /** Forgets the login. */
  clear(): void;
}

/** The login that is waiting for its emailed code. */
export const usePendingLogin = create<PendingLogin>()((set) => ({
  email: null,
  loginId: null,
  codeSent: (email, loginId) => set({ email, loginId }),
  clear: () => set({ email: null, loginId: null }),
}));
