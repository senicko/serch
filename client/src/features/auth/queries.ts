import { queryOptions, type QueryClient } from "@tanstack/react-query";

import { ApiError } from "@/integrations/api";

import { getUser, LOGIN_REQUIRED, type User } from "./api";

export const authKeys = {
  user: ["auth", "user"] as const,
};

/** The logged-in user, or null when nobody is logged in. */
export function userQueryOptions() {
  return queryOptions({
    queryKey: authKeys.user,
    queryFn: () =>
      getUser().catch((error: unknown): null => {
        if (error instanceof ApiError && error.type === LOGIN_REQUIRED) {
          return null;
        }

        throw error;
      }),
  });
}

/** Replaces the logged-in user and drops everything cached for the previous one. */
export async function changeUser(queryClient: QueryClient, user: User | null) {
  await queryClient.cancelQueries();

  queryClient.setQueryData(userQueryOptions().queryKey, user);

  queryClient.removeQueries({
    predicate: (query) => query.queryKey[0] !== authKeys.user[0],
  });
}
