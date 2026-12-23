import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, Link, notFound } from "@tanstack/react-router";

import { DeleteDialog } from "@/components/delete-dialog";
import { RenameDialog } from "@/components/rename-dialog";
import { RouteNotFound } from "@/components/route-not-found";
import { Button } from "@/components/ui/button";
import { MAX_CHAT_TITLE_LENGTH } from "@/features/chats/api";
import {
  chatQueryOptions,
  messagesQueryOptions,
} from "@/features/chats/queries";
import { isNotFoundError } from "@/integrations/api";

import { Page } from "../../-components/page";
import { MessageList } from "./-components/message-list";
import { useDeleteChatMutation } from "./-hooks/use-delete-chat-mutation";
import { useRenameChatMutation } from "./-hooks/use-rename-chat-mutation";

export const Route = createFileRoute("/_app/chats/$chatId")({
  loader: async ({ context: { queryClient }, params: { chatId } }) => {
    try {
      await Promise.all([
        queryClient.query(chatQueryOptions(chatId)),
        queryClient.query(messagesQueryOptions(chatId)),
      ]);
    } catch (error) {
      throw isNotFoundError(error) ? notFound() : error;
    }
  },
  component: ChatPage,
  notFoundComponent: () => (
    <RouteNotFound message="This chat does not exist." />
  ),
});

function ChatPage() {
  const { chatId } = Route.useParams();
  const { data: chat } = useSuspenseQuery(chatQueryOptions(chatId));
  const { data: messages } = useSuspenseQuery(messagesQueryOptions(chatId));
  const renameChatMutation = useRenameChatMutation(chatId);
  const deleteChatMutation = useDeleteChatMutation(chat);

  return (
    <Page
      title={chat.title}
      actions={
        <>
          <Button
            variant="ghost"
            nativeButton={false}
            render={
              <Link
                to="/projects/$projectId"
                params={{ projectId: chat.project_id }}
              />
            }
          >
            Back to project
          </Button>
          <RenameDialog
            title="Rename chat"
            label="Title"
            currentName={chat.title}
            maxLength={MAX_CHAT_TITLE_LENGTH}
            mutation={renameChatMutation}
          />
          <DeleteDialog
            title="Delete this chat?"
            description="Its messages are deleted too. This cannot be undone."
            mutation={deleteChatMutation}
          />
        </>
      }
    >
      <MessageList messages={messages} />
    </Page>
  );
}
