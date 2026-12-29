import { useMutation, useQueryClient } from "@tanstack/react-query";

import {
  chatsQueryOptions,
  removeChat,
} from "@/integrations/api/chats/queries";
import { deleteChat, type Chat } from "@/integrations/api/chats/requests";

/** Deletes a chat with everything cached for it. */
export function useDeleteChatMutation(chat: Chat, onDeleted: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => deleteChat(chat.id),
    onSuccess: () => {
      const chatsOptions = chatsQueryOptions(chat.project_id);

      queryClient.setQueryData(chatsOptions.queryKey, (chats) =>
        chats?.filter(({ id }) => id !== chat.id)
      );
      queryClient.invalidateQueries(chatsOptions);

      onDeleted();
      removeChat(queryClient, chat.id);
    },
  });
}
