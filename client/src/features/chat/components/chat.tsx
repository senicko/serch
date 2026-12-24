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
import { isRunActive, type Run } from "@/integrations/api/runs/requests";

import { useRunConnection } from "../hooks/use-run-connection";
import { ChatRun } from "./chat-run";
import { PromptForm } from "./prompt-form";
import { RunAnnouncement } from "./run-announcement";

interface ChatProps {
  chatId: string;
  /** The runs of the chat, oldest first. */
  runs: Run[];
}

/**
 * Shows the questions and answers of a chat and asks for the next question.
 * A new question moves to the top, and its answer grows below it.
 */
export function Chat({ chatId, runs }: ChatProps) {
  const startRun = useRunConnection(chatId, runs);

  return (
    <>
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
                className="mx-auto w-full max-w-2xl px-6 pb-6"
              >
                {runs.map((run) => (
                  <ChatRun key={run.id} chatId={chatId} run={run} />
                ))}
              </MessageScrollerContent>
            </MessageScrollerViewport>
            <MessageScrollerButton />
          </MessageScroller>
        </MessageScrollerProvider>
      )}
      <RunAnnouncement />
      <div className="mx-auto w-full max-w-2xl px-6 pb-4">
        <PromptForm
          chatId={chatId}
          activeRunId={runs.findLast(isRunActive)?.id}
          startRun={startRun}
        />
      </div>
    </>
  );
}
