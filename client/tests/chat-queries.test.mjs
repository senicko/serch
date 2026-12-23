import assert from "node:assert/strict";
import test from "node:test";
import { QueryClient } from "@tanstack/react-query";

import {
  chatKeys,
  removeProjectChats,
} from "../src/integrations/api/chats/queries.ts";

test("removing the chats of a project keeps those of other projects", () => {
  const queryClient = new QueryClient();

  for (const [chatId, projectId] of [
    ["removed", "deleted-project"],
    ["kept", "other-project"],
  ]) {
    const chat = { id: chatId, project_id: projectId };

    queryClient.setQueryData(chatKeys.list(projectId), [chat]);
    queryClient.setQueryData(chatKeys.detail(chatId), chat);
    queryClient.setQueryData(chatKeys.messages(chatId), []);
  }

  removeProjectChats(queryClient, "deleted-project");

  const remainingKeys = queryClient
    .getQueryCache()
    .getAll()
    .map((query) => query.queryKey);

  assert.deepEqual(remainingKeys, [
    chatKeys.list("other-project"),
    chatKeys.detail("kept"),
    chatKeys.messages("kept"),
  ]);
});
