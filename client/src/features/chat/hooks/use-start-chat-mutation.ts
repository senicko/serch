import { useRef } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";

import {
  chatQueryOptions,
  chatsQueryOptions,
} from "@/integrations/api/chats/queries";
import { startChat, type Chat } from "@/integrations/api/chats/requests";

import { addQueuedRun } from "../receive-run";

interface StartAttempt {
  projectId: string;
  question: string;
  runId: string;
}

/**
 * Creates a chat with its first question and opens it.
 *
 * @param onStarted Called before the chat opens.
 */
export function useStartChatMutation(
  projectId: string,
  onStarted: (chat: Chat) => void
) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const attemptRef = useRef<StartAttempt | null>(null);

  return useMutation({
    mutationFn: async (question: string) => {
      const lastAttempt = attemptRef.current;
      // The server may have saved a question whose answer got lost. The same ID finds that chat.
      const attempt =
        lastAttempt?.projectId === projectId &&
        lastAttempt.question === question
          ? lastAttempt
          : { projectId, question, runId: crypto.randomUUID() };

      attemptRef.current = attempt;

      return {
        chat: await startChat(projectId, attempt.runId, question),
        runId: attempt.runId,
      };
    },
    onSuccess: async ({ chat, runId }, question) => {
      queryClient.setQueryData(chatQueryOptions(chat.id).queryKey, chat);
      queryClient.invalidateQueries(chatsQueryOptions(chat.project_id));
      addQueuedRun(queryClient, chat.id, runId, question);
      onStarted(chat);

      await navigate({ to: "/chats/$chatId", params: { chatId: chat.id } });
    },
  });
}
