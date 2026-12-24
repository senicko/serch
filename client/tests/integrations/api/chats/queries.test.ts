import { QueryClient } from "@tanstack/react-query";
import { expect, test } from "vitest";

import { chatKeys, removeProjectChats } from "@/integrations/api/chats/queries";
import { runKeys } from "@/integrations/api/runs/queries";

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
