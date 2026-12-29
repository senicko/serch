import type { ReactNode } from "react";

import {
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceDescription,
} from "@/components/ui/trace";

import type { CallStep } from "../run-activity";

interface CallGroupProps {
  /** Calls that run at the same time. */
  calls: CallStep[];
  /** Returns the `CallRow` of a call. */
  renderRow: (call: CallStep) => ReactNode;
}

/** A block of tool calls and researchers that run in parallel, with the progress of each. */
export function CallGroup({ calls, renderRow }: CallGroupProps) {
  const doneCount = calls.filter(({ status }) => status === "done").length;
  const isRunning = calls.some(({ status }) => status === "running");
  const title = getTitle(calls);

  return (
    <div className="overflow-hidden rounded-lg border">
      <div className="flex items-center justify-between gap-2 border-b bg-muted px-3 py-1.5 text-xs text-muted-foreground">
        <span className="truncate">
          {isRunning ? `${title} in progress` : title}
        </span>
        <TraceDescription className="text-muted-foreground">
          {doneCount} of {calls.length} done
        </TraceDescription>
      </div>
      <ul aria-label={title} className="divide-y">
        {calls.map((call) => (
          <li key={call.id}>{renderRow(call)}</li>
        ))}
      </ul>
    </div>
  );
}

interface CallRowProps {
  title: ReactNode;
  /** What the row shows once it is opened. Without it, the row cannot be opened. */
  details?: ReactNode;
  /** Whether the details keep their own state while the row is closed. */
  keepMounted?: boolean;
  /** Called when the user opens or closes the row. */
  onToggle: () => void;
}

/** One line of a `CallGroup`, which opens to its details. */
export function CallRow({
  title,
  details,
  keepMounted = false,
  onToggle,
}: CallRowProps) {
  if (details === undefined) {
    return <div className="px-3 py-2">{title}</div>;
  }

  return (
    <TraceCollapsible onOpenChange={onToggle}>
      <TraceCollapsibleTrigger className="w-full justify-between rounded-none px-3 py-2 hover:bg-accent focus-visible:ring-inset">
        {title}
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent
        keepMounted={keepMounted}
        className="mt-1 mr-3 mb-3 ml-[calc(--spacing(5)-1px)] flex flex-col gap-3"
      >
        {details}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  );
}

/** Returns how many researchers and tool calls there are, such as "2 researchers". */
function getTitle(calls: CallStep[]): string {
  const researcherCount = calls.filter(
    ({ type }) => type === "researcher"
  ).length;

  return [
    formatCount(researcherCount, "researcher"),
    formatCount(calls.length - researcherCount, "tool call"),
  ]
    .filter((part) => part !== undefined)
    .join(", ");
}

function formatCount(count: number, noun: string): string | undefined {
  if (count === 0) {
    return undefined;
  }

  return count === 1 ? `1 ${noun}` : `${count} ${noun}s`;
}
