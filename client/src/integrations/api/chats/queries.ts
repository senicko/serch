import { queryOptions, type QueryClient } from "@tanstack/react-query";

import { runKeys } from "@/integrations/api/runs/queries";

import { getChat, listChats, type Chat } from "./requests";

export const chatKeys = {
  details: ["chats", "detail"] as const,
  list: (projectId: string) => ["chats", "list", projectId] as const,
  detail: (chatId: string) => ["chats", "detail", chatId] as const,
};

export function chatsQueryOptions(projectId: string) {
  return queryOptions({
    queryKey: chatKeys.list(projectId),
    queryFn: () => listChats(projectId),
  });
}

export function chatQueryOptions(chatId: string) {
  return queryOptions({
    queryKey: chatKeys.detail(chatId),
    queryFn: () => getChat(chatId),
  });
}

/** Drops everything cached for a chat. */
export function removeChat(queryClient: QueryClient, chatId: string) {
  queryClient.removeQueries(chatQueryOptions(chatId));
  queryClient.removeQueries({ queryKey: runKeys.chat(chatId) });
}

/** Drops everything cached for the chats of a project. */
export function removeProjectChats(
  queryClient: QueryClient,
  projectId: string
) {
  const cachedChats = queryClient.getQueriesData<Chat>({
    queryKey: chatKeys.details,
  });

  for (const [, chat] of cachedChats) {
    if (chat?.project_id === projectId) {
      removeChat(queryClient, chat.id);
    }
  }

  queryClient.removeQueries(chatsQueryOptions(projectId));
}
