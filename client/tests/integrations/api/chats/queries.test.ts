import { QueryClient, QueryObserver } from "@tanstack/react-query";
import { expect, onTestFinished, test, vi } from "vitest";

import {
  chatKeys,
  chatQueryOptions,
  chatsQueryOptions,
  removeProjectChats,
} from "@/integrations/api/chats/queries";
import { runKeys } from "@/integrations/api/runs/queries";

import { answerJson, stubApi } from "../../../support/api";

const MINUTE_MS = 60 * 1000;

test("removing the chats of a project keeps those of other projects", () => {
  const queryClient = new QueryClient();

  for (const [chatId, projectId] of [
    ["removed", "deleted-project"],
    ["kept", "other-project"],
  ]) {
    const chat = { id: chatId, project_id: projectId };

    queryClient.setQueryData(chatKeys.list(projectId), [chat]);
    queryClient.setQueryData(chatKeys.detail(chatId), chat);
    queryClient.setQueryData(runKeys.list(chatId), []);
  }

  removeProjectChats(queryClient, "deleted-project");

  const remainingKeys = queryClient
    .getQueryCache()
    .getAll()
    .map((query) => query.queryKey);

  expect(remainingKeys).toEqual([
    chatKeys.list("other-project"),
    chatKeys.detail("kept"),
    runKeys.list("kept"),
  ]);
});

test("a title that never arrives is asked for only while the chat is new", async () => {
  vi.useFakeTimers();
  onTestFinished(() => {
    vi.useRealTimers();
  });

  const chat = {
    id: "stuck",
    project_id: "project",
    title: "How do they differ?",
    is_title_pending: true,
    created_at: new Date().toISOString(),
  };
  const requests = stubApi({
    "GET /chats/stuck": () => answerJson({ chat }),
    "GET /projects/project/chats": () => answerJson({ chats: [chat] }),
  }).requests;
  const queryClient = new QueryClient();
  const countRequests = () => [
    requests.filter(({ route }) => route === "GET /chats/stuck").length,
    requests.filter(({ route }) => route === "GET /projects/project/chats")
      .length,
  ];

  onTestFinished(
    new QueryObserver(queryClient, chatQueryOptions("stuck")).subscribe(
      () => {}
    )
  );
  onTestFinished(
    new QueryObserver(queryClient, chatsQueryOptions("project")).subscribe(
      () => {}
    )
  );

  await vi.advanceTimersByTimeAsync(MINUTE_MS);
  const countsWhileNew = countRequests();
  await vi.advanceTimersByTimeAsync(2 * MINUTE_MS);
  const countsWhenOld = countRequests();
  await vi.advanceTimersByTimeAsync(10 * MINUTE_MS);

  expect(Math.min(...countsWhileNew)).toBeGreaterThan(10);
  expect(countRequests()).toEqual(countsWhenOld);
});
