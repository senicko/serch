import { QueryClient } from "@tanstack/react-query";
import { expect, test } from "vitest";

import {
  authKeys,
  currentUserQueryOptions,
  replaceCurrentUser,
} from "@/integrations/api/auth/queries";
import { chatKeys } from "@/integrations/api/chats/queries";
import { projectKeys } from "@/integrations/api/projects/queries";

import {
  answerJson,
  answerLoginRequired,
  answerProblem,
  stubApi,
} from "../../../support/api";

const ADA = { id: "ada", email: "ada@example.com" };
const GRACE = { id: "grace", email: "grace@example.com" };

test("replacing the user drops everything cached for the previous one", async () => {
  const queryClient = new QueryClient();

  queryClient.setQueryData(authKeys.user, ADA);
  queryClient.setQueryData(projectKeys.list, []);
  queryClient.setQueryData(chatKeys.messages("chat"), []);

  await replaceCurrentUser(queryClient, GRACE);

  expect(queryClient.getQueriesData({})).toEqual([[authKeys.user, GRACE]]);
});

test("a late answer does not bring the previous user back", async () => {
  const queryClient = new QueryClient();
  let sendAnswer: ((answer: Response) => void) | undefined;
  const lateAnswer = new Promise<Response>((resolve) => {
    sendAnswer = resolve;
  });

  stubApi({ "GET /auth/session": () => lateAnswer });
  queryClient.setQueryData(authKeys.user, ADA);
  const refetch = queryClient.refetchQueries({ queryKey: authKeys.user });

  await replaceCurrentUser(queryClient, null);
  sendAnswer?.(answerJson({ user: ADA }));
  await refetch;
  await new Promise((resolve) => setTimeout(resolve));

  expect(queryClient.getQueryData(authKeys.user)).toBeNull();
});

test("a login-required answer means that nobody is logged in", async () => {
  stubApi({ "GET /auth/session": answerLoginRequired });

  const user = await new QueryClient().fetchQuery(currentUserQueryOptions());

  expect(user).toBeNull();
});

test("a server failure does not count as being logged out", async () => {
  stubApi({
    "GET /auth/session": () => answerProblem("about:blank", 500, "Failed"),
  });

  const request = new QueryClient().fetchQuery(currentUserQueryOptions());

  await expect(request).rejects.toThrow("Failed");
});
