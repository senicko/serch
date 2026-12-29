import { useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CircleAlertIcon, CircleSlashIcon, UnplugIcon } from "lucide-react";

import { Bubble, BubbleContent } from "@/components/ui/bubble";
import { Button } from "@/components/ui/button";
import { Marker, MarkerContent, MarkerIcon } from "@/components/ui/marker";
import { Message, MessageContent } from "@/components/ui/message";
import { MessageScrollerItem } from "@/components/ui/message-scroller";
import { runEventsQueryOptions } from "@/integrations/api/runs/queries";
import { isRunActive, type Run } from "@/integrations/api/runs/requests";

import { getRunActivity, QUEUED_ACTIVITY, splitAnswer } from "../run-activity";
import { useLiveRunStore } from "../store/use-live-run-store";
import { CitedMarkdown } from "./cited-markdown";
import { RunSteps } from "./run-steps";

/** Lays an item out even while it is off the screen, so that the scroller knows its real height. */
const REAL_HEIGHT = "[content-visibility:visible]";

interface ChatRunProps {
  chatId: string;
  run: Run;
}

/** Shows a question with its answer and the steps that led to it. */
export function ChatRun({ chatId, run }: ChatRunProps) {
  /** What the user chose, undefined until then. */
  const [areStepsOpen, setAreStepsOpen] = useState<boolean>();
  const answerRef = useRef<HTMLDivElement>(null);
  const liveRun = useLiveRunStore(({ liveRuns }) =>
    liveRuns[chatId]?.runId === run.id ? liveRuns[chatId] : undefined
  );
  const clearLiveRun = useLiveRunStore((state) => state.clearLiveRun);
  const isActive = isRunActive(run);
  const isCompleted = run.status === "completed";
  const {
    data: storedActivity,
    isError: hasLoadingFailed,
    refetch,
  } = useQuery({
    ...runEventsQueryOptions(chatId, run.id),
    select: getRunActivity,
    // An answer that was not completed exists only in the events.
    enabled: !isActive && (!isCompleted || areStepsOpen === true),
  });

  const activity = isActive
    ? (liveRun?.activity ?? QUEUED_ACTIVITY)
    : storedActivity;
  const { steps, answer } = splitAnswer(activity?.steps ?? []);
  const question = run.messages.find(({ role }) => role === "user");
  const storedAnswer = run.messages.find(({ role }) => role === "assistant");
  const answerText = storedAnswer?.content ?? answer?.text;
  const citations = storedAnswer
    ? storedAnswer.metadata?.["serch.citations"]
    : answer?.citations;

  const handleReconnect = () => {
    clearLiveRun(chatId);
    // The button disappears, and the focus would be lost with it.
    answerRef.current?.focus();
  };

  return (
    <>
      <MessageScrollerItem
        messageId={run.id}
        scrollAnchor
        className={REAL_HEIGHT}
      >
        <Message align="end">
          <MessageContent>
            <h2 className="sr-only">Question</h2>
            <Bubble variant="muted" align="end">
              <BubbleContent className="whitespace-pre-wrap">
                {question?.content}
              </BubbleContent>
            </Bubble>
          </MessageContent>
        </Message>
      </MessageScrollerItem>
      <MessageScrollerItem
        messageId={`${run.id}-answer`}
        className={REAL_HEIGHT}
      >
        <Message>
          <MessageContent
            ref={answerRef}
            tabIndex={-1}
            className="outline-none"
          >
            <h2 className="sr-only">Answer</h2>
            <RunSteps
              steps={activity && steps}
              isLive={isActive && !liveRun?.isDisconnected}
              isQueued={activity?.status === "queued"}
              hasAnswer={Boolean(answerText)}
              isOpen={areStepsOpen}
              onOpenChange={setAreStepsOpen}
              hasLoadingFailed={hasLoadingFailed}
              onRetry={refetch}
            />
            {answerText && (
              <CitedMarkdown markdown={answerText} citations={citations} />
            )}
            {isActive && liveRun?.isDisconnected && (
              <Marker role="alert">
                <MarkerIcon>
                  <UnplugIcon />
                </MarkerIcon>
                <MarkerContent>The connection was lost.</MarkerContent>
                <Button variant="outline" size="sm" onClick={handleReconnect}>
                  Reconnect
                </Button>
              </Marker>
            )}
            <RunOutcome run={run} />
          </MessageContent>
        </Message>
      </MessageScrollerItem>
    </>
  );
}

const FAILURE_MESSAGES: Record<string, string> = {
  "run-timed-out": "The answer took too long. Ask a narrower question.",
  "too-many-attempts":
    "The answer broke off several times. Ask the question again.",
  "workflow-unavailable":
    "This research method is no longer available. Ask the question again.",
};

const DEFAULT_FAILURE_MESSAGE =
  "Something went wrong while answering. Ask the question again.";

/** Says why an ended run has no complete answer. */
function RunOutcome({ run }: { run: Run }) {
  if (run.status === "cancelled") {
    return (
      <Marker>
        <MarkerIcon>
          <CircleSlashIcon />
        </MarkerIcon>
        <MarkerContent>You cancelled this answer.</MarkerContent>
      </Marker>
    );
  }

  if (run.status === "failed") {
    return (
      <Marker>
        <MarkerIcon>
          <CircleAlertIcon />
        </MarkerIcon>
        <MarkerContent>
          {FAILURE_MESSAGES[run.error_code ?? ""] ?? DEFAULT_FAILURE_MESSAGE}
        </MarkerContent>
      </Marker>
    );
  }

  return null;
}
