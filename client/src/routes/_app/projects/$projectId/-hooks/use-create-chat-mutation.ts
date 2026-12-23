import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";

import { createChat } from "@/features/chats/api";
import { chatQueryOptions, chatsQueryOptions } from "@/features/chats/queries";

/** Creates a chat in a project and opens it. */
export function useCreateChatMutation(projectId: string) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: () => createChat(projectId),
    onSuccess: async (chat) => {
      queryClient.setQueryData(chatQueryOptions(chat.id).queryKey, chat);
      queryClient.invalidateQueries(chatsQueryOptions(projectId));

      await navigate({ to: "/chats/$chatId", params: { chatId: chat.id } });
    },
  });
}
