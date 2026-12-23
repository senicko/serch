import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";

import { createChat } from "@/integrations/api/chats/requests";
import {
  chatQueryOptions,
  chatsQueryOptions,
} from "@/integrations/api/chats/queries";

import { useCollapsedProjectsStore } from "../-store/use-collapsed-projects-store";

/** Creates a chat in the given project, opens it and shows it in the sidebar. */
export function useCreateChatMutation() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const expandProject = useCollapsedProjectsStore(
    (state) => state.expandProject
  );

  return useMutation({
    mutationFn: createChat,
    onSuccess: async (chat) => {
      queryClient.setQueryData(chatQueryOptions(chat.id).queryKey, chat);
      queryClient.invalidateQueries(chatsQueryOptions(chat.project_id));
      expandProject(chat.project_id);

      await navigate({ to: "/chats/$chatId", params: { chatId: chat.id } });
    },
  });
}
