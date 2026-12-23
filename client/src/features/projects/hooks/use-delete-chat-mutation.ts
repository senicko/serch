import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useRouter } from "@tanstack/react-router";

import {
  chatQueryOptions,
  chatsQueryOptions,
  messagesQueryOptions,
} from "@/integrations/api/chats/queries";
import { deleteChat, type Chat } from "@/integrations/api/chats/requests";

/** Deletes a chat and drops everything cached for it. Opens its project if the chat was open. */
export function useDeleteChatMutation(chat: Chat) {
  const queryClient = useQueryClient();
  const router = useRouter();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: () => deleteChat(chat.id),
    onSuccess: async () => {
      const chatsOptions = chatsQueryOptions(chat.project_id);

      queryClient.setQueryData(chatsOptions.queryKey, (chats) =>
        chats?.filter(({ id }) => id !== chat.id)
      );
      queryClient.invalidateQueries(chatsOptions);

      const isChatOpen = router.matchRoute({
        to: "/chats/$chatId",
        params: { chatId: chat.id },
      });

      if (isChatOpen) {
        await navigate({
          to: "/projects/$projectId",
          params: { projectId: chat.project_id },
          replace: true,
        });
      }

      queryClient.removeQueries(chatQueryOptions(chat.id));
      queryClient.removeQueries(messagesQueryOptions(chat.id));
    },
  });
}
