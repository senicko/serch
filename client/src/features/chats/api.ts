import { api } from "@/integrations/api";

export interface Chat {
  id: string;
  project_id: string;
  title: string;
  created_at: string;
}

/** A stored message in the AG-UI format. */
export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
}

interface ChatAnswer {
  chat: Chat;
}

export const MAX_CHAT_TITLE_LENGTH = 200;

/** The chats of a project, newest first. */
export const listChats = (projectId: string) =>
  api
    .request<{ chats: Chat[] }>("GET", `/projects/${projectId}/chats`)
    .then((answer) => answer.chats);

export const getChat = (chatId: string) =>
  api
    .request<ChatAnswer>("GET", `/chats/${chatId}`)
    .then((answer) => answer.chat);

/** Creates a chat with the default title. */
export const createChat = (projectId: string) =>
  api
    .request<ChatAnswer>("POST", `/projects/${projectId}/chats`, {})
    .then((answer) => answer.chat);

export const renameChat = (chatId: string, title: string) =>
  api
    .request<ChatAnswer>("PATCH", `/chats/${chatId}`, { title })
    .then((answer) => answer.chat);

/** Deletes a chat with its messages. */
export const deleteChat = (chatId: string) =>
  api.request<void>("DELETE", `/chats/${chatId}`);

/** The messages of a chat, oldest first. */
export const listMessages = (chatId: string) =>
  api
    .request<{ messages: Message[] }>("GET", `/chats/${chatId}/messages`)
    .then((answer) => answer.messages);
