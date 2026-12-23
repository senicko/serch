import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";

import { deleteChat, type Chat } from "@/features/chats/api";
import {
  chatQueryOptions,
  chatsQueryOptions,
  messagesQueryOptions,
} from "@/features/chats/queries";

/** Deletes a chat, opens its project and drops everything cached for the chat. */
export function useDeleteChatMutation(chat: Chat) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: () => deleteChat(chat.id),
    onSuccess: async () => {
      queryClient.invalidateQueries(chatsQueryOptions(chat.project_id));

      await navigate({
        to: "/projects/$projectId",
        params: { projectId: chat.project_id },
        replace: true,
      });

      queryClient.removeQueries(chatQueryOptions(chat.id));
      queryClient.removeQueries(messagesQueryOptions(chat.id));
    },
  });
}
