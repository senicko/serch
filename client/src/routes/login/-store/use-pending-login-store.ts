import { create } from "zustand";

interface PendingLoginState {
  /** Address the code was sent to, null until one was sent. */
  email: string | null;
  /** Login the code belongs to, null until one was sent. */
  loginId: string | null;
  /** Waits for the code of a login, replacing an earlier one. */
  setPendingLogin(email: string, loginId: string): void;
  /** Forgets the login. */
  clearPendingLogin(): void;
}

/** The login that is waiting for its emailed code. */
export const usePendingLoginStore = create<PendingLoginState>()((set) => ({
  email: null,
  loginId: null,
  setPendingLogin: (email, loginId) =>
    set({
      email,
      loginId,
    }),
  clearPendingLogin: () =>
    set({
      email: null,
      loginId: null,
    }),
}));
