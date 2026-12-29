import { useMutation, useQueryClient } from "@tanstack/react-query";

import { isNotFoundError } from "@/integrations/api/api";
import {
  chatsQueryOptions,
  removeChat,
} from "@/integrations/api/chats/queries";
import { deleteChat, type Chat } from "@/integrations/api/chats/requests";

/**
 * Deletes chats of one project with everything cached for them.
 * It fails if any chat could not be deleted, but the others are gone then.
 *
 * @param onDeleted Receives the chats that are gone, also if others could not be deleted.
 */
export function useDeleteChatsMutation(
  projectId: string,
  chats: Chat[],
  onDeleted: (deletedChats: Chat[]) => void
) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async () => {
      const results = await Promise.all(chats.map(tryToDeleteChat));
      const deletedChats = chats.filter((_, index) => !results[index].error);
      const deletedChatIds = deletedChats.map(({ id }) => id);
      const chatsOptions = chatsQueryOptions(projectId);

      queryClient.setQueryData(chatsOptions.queryKey, (cachedChats) =>
        cachedChats?.filter(({ id }) => !deletedChatIds.includes(id))
      );
      queryClient.invalidateQueries(chatsOptions);

      onDeleted(deletedChats);
      deletedChatIds.forEach((chatId) => removeChat(queryClient, chatId));

      const failure = results.find(({ error }) => error);

      if (failure) {
        throw failure.error;
      }
    },
  });
}

/** Deletes a chat and returns the error if it still exists. */
async function tryToDeleteChat({ id }: Chat): Promise<{ error?: unknown }> {
  try {
    await deleteChat(id);
  } catch (error) {
    if (!isNotFoundError(error)) {
      return { error };
    }
  }

  return {};
}
