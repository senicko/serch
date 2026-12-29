import { api } from "@/integrations/api";

export interface Chat {
  id: string;
  project_id: string;
  title: string;
  /** Whether a generated title will soon replace the beginning of the question. */
  is_title_pending: boolean;
  created_at: string;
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

/**
 * Creates a chat with its first question and starts the run that answers it.
 *
 * @param runId A new UUID for the run. Sending it again returns the chat that it has started.
 */
export const startChat = (projectId: string, runId: string, question: string) =>
  api
    .request<ChatAnswer>("POST", `/projects/${projectId}/chats`, {
      run_id: runId,
      question,
    })
    .then((answer) => answer.chat);

export const renameChat = (chatId: string, title: string) =>
  api
    .request<ChatAnswer>("PATCH", `/chats/${chatId}`, { title })
    .then((answer) => answer.chat);

/** Deletes a chat with its messages. */
export const deleteChat = (chatId: string) =>
  api.request<void>("DELETE", `/chats/${chatId}`);
