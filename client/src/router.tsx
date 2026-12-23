import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";
import { createRouter } from "@tanstack/react-router";

import { RouteError } from "@/components/route-error";
import { RouteNotFound } from "@/components/route-not-found";
import {
  isLoginRequiredError,
  replaceCurrentUser,
} from "@/integrations/api/auth/queries";
import { ApiError } from "@/integrations/api";
import { routeTree } from "@/routeTree.gen";

const MAX_QUERY_RETRIES = 2;
const QUERY_STALE_TIME_MS = 10_000;

const PENDING_MS = 400;

/** Whether the API answered and would give the same answer again. */
function isClientError(error: Error) {
  return error instanceof ApiError && error.status >= 400 && error.status < 500;
}

/** Forgets the user once their session has ended, which leads to the login page. */
function handleRequestError(error: Error) {
  if (isLoginRequiredError(error)) {
    replaceCurrentUser(queryClient, null);
  }
}

export const queryClient = new QueryClient({
  queryCache: new QueryCache({ onError: handleRequestError }),
  mutationCache: new MutationCache({ onError: handleRequestError }),
  defaultOptions: {
    mutations: {
      networkMode: "always",
    },
    queries: {
      networkMode: "always",
      staleTime: QUERY_STALE_TIME_MS,
      retry: (failureCount, error) =>
        failureCount < MAX_QUERY_RETRIES && !isClientError(error),
    },
  },
});

export const router = createRouter({
  routeTree,
  context: {
    queryClient,
  },
  defaultPreload: "intent",
  defaultPreloadStaleTime: 0,
  defaultPendingMs: PENDING_MS,
  defaultErrorComponent: RouteError,
  defaultNotFoundComponent: () => <RouteNotFound />,
});

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
