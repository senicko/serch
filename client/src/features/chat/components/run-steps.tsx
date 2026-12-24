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
  isRunActive: boolean;
  /** Whether the model has sent anything yet. */
  isQueued: boolean;
  hasAnswer: boolean;
  /** What the user chose. Until then the steps are open while they lead to an answer. */
  isOpen: boolean | undefined;
  onOpenChange: (isOpen: boolean) => void;
  /** Whether loading the steps has failed. */
  hasFailed: boolean;
  onRetry: () => void;
}

/** Shows how an answer comes about, or came about. It is one line that opens to the steps. */
export function RunSteps({
  steps,
  isRunActive,
  isQueued,
  hasAnswer,
  isOpen,
  onOpenChange,
  hasFailed,
  onRetry,
}: RunStepsProps) {
  const line = (
    <TraceLine status={isRunActive ? "running" : undefined}>
      <TraceIcon>{isRunActive ? <Spinner /> : <ListTreeIcon />}</TraceIcon>
      <TraceTitle>{getTitle(isRunActive, isQueued)}</TraceTitle>
    </TraceLine>
  );

  if (steps?.length === 0) {
    return isRunActive ? line : null;
  }

  return (
    <TraceCollapsible
      open={isOpen ?? (isRunActive && !hasAnswer)}
      onOpenChange={onOpenChange}
      // A short text before a tool call looks like an answer at first. The delay keeps the steps
      // from closing and opening again for it.
      className={cn(isOpen === undefined && "*:data-ending-style:delay-1000")}
    >
      <TraceCollapsibleTrigger>{line}</TraceCollapsibleTrigger>
      <TraceCollapsibleContent keepMounted>
        {steps && (
          <StepList steps={steps} onToggle={() => onOpenChange(true)} />
        )}
        {!steps && !hasFailed && <Spinner aria-label="Loading the steps" />}
        {!steps && hasFailed && (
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

function getTitle(isRunActive: boolean, isQueued: boolean) {
  if (!isRunActive) {
    return "Steps";
  }

  return isQueued ? "Starting" : "Working";
}
