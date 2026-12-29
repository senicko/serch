import { useQuery } from "@tanstack/react-query";

import { LoadError } from "@/components/load-error";
import { TopFade } from "@/components/top-fade";
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyTitle,
} from "@/components/ui/empty";
import {
  MessageScroller,
  MessageScrollerButton,
  MessageScrollerContent,
  MessageScrollerProvider,
  MessageScrollerViewport,
} from "@/components/ui/message-scroller";
import { Spinner } from "@/components/ui/spinner";
import { isNotFoundError } from "@/integrations/api";
import { runsQueryOptions } from "@/integrations/api/runs/queries";
import { isRunActive, type Run } from "@/integrations/api/runs/requests";

import { useRunConnection } from "../hooks/use-run-connection";
import { OpenCitationContext } from "../open-citation-context";
import { ChatRun } from "./chat-run";
import { PromptForm } from "./prompt-form";
import { RunAnnouncement } from "./run-announcement";

interface ChatProps {
  chatId: string;
  /** Receives the ID of the cited chunk. */
  onOpenCitation: (chunkId: string) => void;
}

/** Shows the questions and answers of a chat and asks for the next question. */
export function Chat({ chatId, onOpenCitation }: ChatProps) {
  const { data: runs, error, refetch } = useQuery(runsQueryOptions(chatId));

  if (runs) {
    return (
      <OpenCitationContext value={onOpenCitation}>
        <LoadedChat chatId={chatId} runs={runs} />
      </OpenCitationContext>
    );
  }

  if (!error) {
    return <Spinner aria-label="Loading the chat" className="mx-auto mt-4" />;
  }

  return isNotFoundError(error) ? (
    <LoadError message="This chat was deleted." />
  ) : (
    <LoadError message={error.message} onRetry={() => void refetch()} />
  );
}

interface LoadedChatProps {
  chatId: string;
  /** The runs of the chat, oldest first. */
  runs: Run[];
}

function LoadedChat({ chatId, runs }: LoadedChatProps) {
  const sendMutation = useRunConnection(chatId, runs);

  return (
    <div className="flex h-full flex-col gap-4">
      {runs.length === 0 ? (
        <Empty>
          <EmptyHeader>
            <EmptyTitle>What do you want to find out?</EmptyTitle>
            <EmptyDescription>
              Ask your first question below. You can watch how the answer comes
              about.
            </EmptyDescription>
          </EmptyHeader>
        </Empty>
      ) : (
        <MessageScrollerProvider defaultScrollPosition="last-anchor">
          <MessageScroller className="flex-1">
            <MessageScrollerViewport>
              <MessageScrollerContent
                // RunAnnouncement speaks instead, because an answer grows in many small pieces.
                aria-live="off"
                className="mx-auto w-full max-w-3xl px-6 py-6"
              >
                {runs.map((run) => (
                  <ChatRun key={run.id} chatId={chatId} run={run} />
                ))}
              </MessageScrollerContent>
            </MessageScrollerViewport>
            <TopFade />
            <MessageScrollerButton />
          </MessageScroller>
        </MessageScrollerProvider>
      )}
      <RunAnnouncement chatId={chatId} />
      <div className="mx-auto w-full max-w-3xl px-6 pb-4">
        <PromptForm
          activeRunId={runs.findLast(isRunActive)?.id}
          sendMutation={sendMutation}
        />
      </div>
    </div>
  );
}
