import { queryOptions } from "@tanstack/react-query";

import { getChat, listChats, listMessages } from "./api";

export const chatKeys = {
  all: ["chats"] as const,
  list: (projectId: string) => ["chats", "list", projectId] as const,
  detail: (chatId: string) => ["chats", "detail", chatId] as const,
  messages: (chatId: string) => ["chats", "messages", chatId] as const,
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

export function messagesQueryOptions(chatId: string) {
  return queryOptions({
    queryKey: chatKeys.messages(chatId),
    queryFn: () => listMessages(chatId),
  });
}
