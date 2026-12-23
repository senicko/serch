import { useMutation, useQueryClient } from "@tanstack/react-query";

import { renameChat } from "@/features/chats/api";
import { chatQueryOptions, chatsQueryOptions } from "@/features/chats/queries";

export function useRenameChatMutation(chatId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (title: string) => renameChat(chatId, title),
    onSuccess: (chat) => {
      queryClient.setQueryData(chatQueryOptions(chatId).queryKey, chat);
      queryClient.invalidateQueries(chatsQueryOptions(chat.project_id));
    },
  });
}
