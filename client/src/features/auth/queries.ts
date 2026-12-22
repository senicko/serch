import { queryOptions, type QueryClient } from "@tanstack/react-query";

import { ApiError } from "@/integrations/api";

import { getCurrentUser, LOGIN_REQUIRED_PROBLEM, type User } from "./api";

export const authKeys = {
  user: ["auth", "user"] as const,
};

/** The logged-in user, or null when nobody is logged in. */
export function currentUserQueryOptions() {
  return queryOptions({
    queryKey: authKeys.user,
    queryFn: () =>
      getCurrentUser().catch((error: unknown): null => {
        if (
          error instanceof ApiError &&
          error.type === LOGIN_REQUIRED_PROBLEM
        ) {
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
