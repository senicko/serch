import { queryOptions, type QueryClient } from "@tanstack/react-query";

import { ApiError } from "@/integrations/api";

import { getCurrentUser, LOGIN_REQUIRED_PROBLEM, type User } from "./requests";

export const authKeys = {
  user: ["auth", "user"] as const,
};

/** Whether the API refused a request because the session is missing or has ended. */
export function isLoginRequiredError(error: unknown): boolean {
  return error instanceof ApiError && error.type === LOGIN_REQUIRED_PROBLEM;
}

/** The logged-in user, or null when nobody is logged in. */
export function currentUserQueryOptions() {
  return queryOptions({
    queryKey: authKeys.user,
    queryFn: () =>
      getCurrentUser().catch((error: unknown): null => {
        if (isLoginRequiredError(error)) {
          return null;
        }

        throw error;
      }),
  });
}

/** Replaces the logged-in user and drops everything cached for the previous one. */
export async function replaceCurrentUser(
  queryClient: QueryClient,
  user: User | null
) {
  await queryClient.cancelQueries();

  queryClient.setQueryData(currentUserQueryOptions().queryKey, user);
  queryClient.removeQueries({
    predicate: (query) => query.queryKey[0] !== authKeys.user[0],
  });
}
