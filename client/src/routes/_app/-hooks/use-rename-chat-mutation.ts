import { useMutation, useQueryClient } from "@tanstack/react-query";

import { renameChat } from "@/integrations/api/chats/requests";
import {
  chatQueryOptions,
  chatsQueryOptions,
} from "@/integrations/api/chats/queries";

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
