import { ListTreeIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import {
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@/components/ui/trace";
import { cn } from "@/lib/utils";

import type { Step } from "../run-activity";
import { StepList } from "./step-list";

interface RunStepsProps {
  /** Undefined while the steps of an old run are not loaded. */
  steps: Step[] | undefined;
  /** Whether more steps may still arrive. */
  isLive: boolean;
  /** Whether the run is still waiting for its first event. */
  isQueued: boolean;
  hasAnswer: boolean;
  /** What the user chose. Until then the steps are open while they lead to an answer. */
  isOpen: boolean | undefined;
  onOpenChange: (isOpen: boolean) => void;
  /** Whether loading the steps has failed. */
  hasLoadingFailed: boolean;
  onRetry: () => void;
}

/** Shows how an answer comes about, or came about. It is one line that opens to the steps. */
export function RunSteps({
  steps,
  isLive,
  isQueued,
  hasAnswer,
  isOpen,
  onOpenChange,
  hasLoadingFailed,
  onRetry,
}: RunStepsProps) {
  const line = (
    <TraceLine status={isLive ? "running" : undefined}>
      <TraceIcon>
        {isLive ? (
          <Spinner className="size-3.5" />
        ) : (
          <ListTreeIcon className="size-3.5" />
        )}
      </TraceIcon>
      <TraceTitle>{getTitle(isLive, isQueued)}</TraceTitle>
    </TraceLine>
  );

  if (steps?.length === 0) {
    return isLive ? line : null;
  }

  return (
    <TraceCollapsible
      open={isOpen ?? (isLive && !hasAnswer)}
      onOpenChange={onOpenChange}
      // A short text before a tool call looks like an answer at first. The delay keeps the steps
      // from closing and opening again for it.
      className={cn(isOpen === undefined && "*:data-ending-style:delay-1000")}
    >
      <TraceCollapsibleTrigger>{line}</TraceCollapsibleTrigger>
      <TraceCollapsibleContent keepMounted className="mt-3">
        {steps && (
          <StepList steps={steps} onToggle={() => onOpenChange(true)} />
        )}
        {!steps && !hasLoadingFailed && (
          <Spinner aria-label="Loading the steps" />
        )}
        {!steps && hasLoadingFailed && (
          <div role="alert" className="flex items-center gap-2 text-sm">
            The steps could not be loaded.
            <Button variant="outline" size="sm" onClick={onRetry}>
              Try again
            </Button>
          </div>
        )}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  );
}

function getTitle(isLive: boolean, isQueued: boolean) {
  if (!isLive) {
    return "Steps";
  }

  return isQueued ? "Starting" : "Working";
}
