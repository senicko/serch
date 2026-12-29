import { createFileRoute, notFound, redirect } from "@tanstack/react-router";

import { RouteNotFound } from "@/components/route-not-found";
import { useWorkspaceStore } from "@/features/workspace/store/use-workspace-store";
import { isNotFoundError } from "@/integrations/api";
import { chatQueryOptions } from "@/integrations/api/chats/queries";
import type { Chat } from "@/integrations/api/chats/requests";

/** Opens a chat as a tab in the workspace of its project. */
export const Route = createFileRoute("/_app/chats/$chatId")({
  loader: async ({ context: { queryClient }, params: { chatId }, preload }) => {
    let chat: Chat;

    try {
      chat = await queryClient.query(chatQueryOptions(chatId));
    } catch (error) {
      throw isNotFoundError(error) ? notFound() : error;
    }

    if (!preload) {
      useWorkspaceStore
        .getState()
        .openTab(chat.project_id, { kind: "chat", chatId });
    }

    throw redirect({
      to: "/projects/$projectId",
      params: { projectId: chat.project_id },
    });
  },
  notFoundComponent: () => (
    <RouteNotFound message="This chat does not exist." />
  ),
});
