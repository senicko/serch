import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, notFound } from "@tanstack/react-router";

import { RouteNotFound } from "@/components/route-not-found";
import { Chat } from "@/features/chat/components/chat";
import { isNotFoundError } from "@/integrations/api";
import { chatQueryOptions } from "@/integrations/api/chats/queries";
import { runsQueryOptions } from "@/integrations/api/runs/queries";
import { loadMarkdownParser } from "@/lib/markdown-parser";

export const Route = createFileRoute("/_app/chats/$chatId")({
  loader: async ({ context: { queryClient }, params: { chatId } }) => {
    try {
      await Promise.all([
        queryClient.query(chatQueryOptions(chatId)),
        queryClient.query(runsQueryOptions(chatId)),
        // Answers that appear late would move the question that the page opens at.
        loadMarkdownParser(),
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
  const { data: runs } = useSuspenseQuery(runsQueryOptions(chatId));

  return (
    // The chat scrolls inside the space that the header of the app leaves.
    <main className="flex h-[calc(100svh-(--spacing(12)))] flex-col gap-4">
      <h1 className="mx-auto w-full max-w-2xl truncate px-6 text-xl font-medium">
        {chat.title}
      </h1>
      <Chat key={chatId} chatId={chatId} runs={runs} />
    </main>
  );
}
