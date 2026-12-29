import { queryOptions, type QueryClient } from "@tanstack/react-query";

import { runKeys } from "@/integrations/api/runs/queries";

import { getChat, listChats, type Chat } from "./requests";

const TITLE_POLL_INTERVAL_MS = 1000;

export const chatKeys = {
  details: ["chats", "detail"] as const,
  list: (projectId: string) => ["chats", "list", projectId] as const,
  detail: (chatId: string) => ["chats", "detail", chatId] as const,
};

/** The chats of a project, loaded again every second while a title is being generated. */
export function chatsQueryOptions(projectId: string) {
  return queryOptions({
    queryKey: chatKeys.list(projectId),
    queryFn: () => listChats(projectId),
    refetchInterval: ({ state }) =>
      state.data?.some((chat) => chat.is_title_pending) &&
      TITLE_POLL_INTERVAL_MS,
  });
}

/** A chat, loaded again every second while its title is being generated. */
export function chatQueryOptions(chatId: string) {
  return queryOptions({
    queryKey: chatKeys.detail(chatId),
    queryFn: () => getChat(chatId),
    refetchInterval: ({ state }) =>
      state.data?.is_title_pending && TITLE_POLL_INTERVAL_MS,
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
