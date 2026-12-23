import { afterEach, expect, test, vi } from "vitest";

import { authKeys } from "@/integrations/api/auth/queries";
import { projectsQueryOptions } from "@/integrations/api/projects/queries";
import { createProject } from "@/integrations/api/projects/requests";
import { chatKeys } from "@/integrations/api/chats/queries";
import { queryClient } from "@/router";

import { answerLoginRequired, answerProblem, stubApi } from "./support/api";

afterEach(() => queryClient.clear());

const loadProjects = () =>
  queryClient.fetchQuery({ ...projectsQueryOptions(), retryDelay: 0 });

const saveProject = () =>
  queryClient
    .getMutationCache()
    .build(queryClient, { mutationFn: () => createProject("Attention") })
    .execute(undefined);

test.each([
  ["query", loadProjects],
  ["mutation", saveProject],
])(
  "a %s refused because the session ended forgets the user and their data",
  async (_, sendRequest) => {
    stubApi({
      "GET /projects": answerLoginRequired,
      "POST /projects": answerLoginRequired,
    });
    queryClient.setQueryData(authKeys.user, { id: "ada", email: "a@b.c" });
    queryClient.setQueryData(chatKeys.messages("chat"), []);

    await expect(sendRequest()).rejects.toThrow("Log in and try again.");

    await vi.waitFor(() =>
      expect(queryClient.getQueriesData({})).toEqual([[authKeys.user, null]])
    );
  }
);

test.each([
  ["a refused request is not repeated", 404, 1],
  ["a server failure is tried three times", 500, 3],
])("%s", async (_, status, expectedRequests) => {
  const { requests } = stubApi({
    "GET /projects": () => answerProblem("about:blank", status, "Failed"),
  });

  await expect(loadProjects()).rejects.toThrow("Failed");

  expect(requests).toHaveLength(expectedRequests);
});
