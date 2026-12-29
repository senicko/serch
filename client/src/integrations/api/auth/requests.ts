import { api } from "@/integrations/api";

export interface User {
  id: string;
  email: string;
}

interface SessionAnswer {
  user: User;
}

export const LOGIN_REQUIRED_PROBLEM = "/problems/login-required";
export const INVALID_REQUEST_PROBLEM = "/problems/invalid-request";

/** Emails a login code and resolves the login ID it belongs to. */
export const requestLoginCode = (email: string) =>
  api
    .request<{ login_id: string }>("POST", "/auth/codes", { email })
    .then((answer) => answer.login_id);

/** Exchanges a code for a session cookie and resolves the user. */
export const logIn = (loginId: string, code: string) =>
  api
    .request<SessionAnswer>("POST", "/auth/session", {
      login_id: loginId,
      code,
    })
    .then((answer) => answer.user);

/**
 * The logged-in user.
 *
 * @throws ApiError with the login required problem if there is none.
 */
export const getCurrentUser = () =>
  api
    .request<SessionAnswer>("GET", "/auth/session")
    .then((answer) => answer.user);

/** Ends the current session. */
export const logOut = () => api.request<void>("DELETE", "/auth/session");
