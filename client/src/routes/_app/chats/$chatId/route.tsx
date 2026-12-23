import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, notFound } from "@tanstack/react-router";

import { RouteNotFound } from "@/components/route-not-found";
import {
  chatQueryOptions,
  messagesQueryOptions,
} from "@/integrations/api/chats/queries";
import { isNotFoundError } from "@/integrations/api";

import { Page } from "../../-components/page";
import { MessageList } from "./-components/message-list";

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

  return (
    <Page title={chat.title}>
      <MessageList messages={messages} />
    </Page>
  );
}
