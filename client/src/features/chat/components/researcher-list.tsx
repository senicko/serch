import type { ReactNode } from "react";
import {
  CircleAlertIcon,
  CircleSlashIcon,
  TelescopeIcon,
  type LucideIcon,
} from "lucide-react";

import { JumpingDots } from "@/components/jumping-dots";
import {
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceDescription,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@/components/ui/trace";

import type { ResearcherStep, StepStatus } from "../run-activity";

interface ResearcherListProps {
  /** Researchers that work at the same time. */
  researchers: ResearcherStep[];
  /** Returns what a researcher shows once it is opened. */
  renderDetails: (researcher: ResearcherStep) => ReactNode;
  /** Called when the user opens or closes a researcher. */
  onToggle: () => void;
}

/** A block of researchers that work in parallel, with the progress of each. */
export function ResearcherList({
  researchers,
  renderDetails,
  onToggle,
}: ResearcherListProps) {
  const count = researchers.length;
  const doneCount = researchers.filter(
    ({ status }) => status === "done"
  ).length;
  const isRunning = researchers.some(({ status }) => status === "running");
  const title = count === 1 ? "1 researcher" : `${count} researchers`;

  return (
    <div className="overflow-hidden rounded-lg border">
      <div className="flex items-center justify-between gap-2 border-b bg-muted px-3 py-1.5 text-xs text-muted-foreground">
        <span className="truncate">
          {isRunning ? `${title} working` : title}
        </span>
        <TraceDescription className="text-muted-foreground">
          {doneCount} of {count} done
        </TraceDescription>
      </div>
      <ul aria-label="Researchers" className="divide-y">
        {researchers.map((researcher) => (
          <li key={researcher.id}>
            <TraceCollapsible onOpenChange={onToggle}>
              <TraceCollapsibleTrigger className="w-full justify-between rounded-none px-3 py-2 hover:bg-accent focus-visible:ring-inset">
                <ResearcherTitle researcher={researcher} />
              </TraceCollapsibleTrigger>
              <TraceCollapsibleContent
                keepMounted
                className="mt-1 mr-3 mb-3 ml-[calc(--spacing(5)-1px)] flex flex-col gap-3"
              >
                {renderDetails(researcher)}
              </TraceCollapsibleContent>
            </TraceCollapsible>
          </li>
        ))}
      </ul>
    </div>
  );
}

const STATUS_LABELS: Record<StepStatus, string> = {
  running: "Researching",
  done: "Researched",
  failed: "Failed to research",
  stopped: "Stopped researching",
};

const ENDED_ICONS: Record<Exclude<StepStatus, "running">, LucideIcon> = {
  done: TelescopeIcon,
  failed: CircleAlertIcon,
  stopped: CircleSlashIcon,
};

function ResearcherTitle({ researcher }: { researcher: ResearcherStep }) {
  const { status, question } = researcher;

  return (
    <TraceLine status={status === "failed" ? "error" : undefined}>
      <TraceIcon>
        {status === "running" ? <JumpingDots /> : <EndedIcon status={status} />}
      </TraceIcon>
      <TraceTitle>
        <span className="sr-only">{STATUS_LABELS[status]}: </span>
        {question}
      </TraceTitle>
    </TraceLine>
  );
}

function EndedIcon({ status }: { status: keyof typeof ENDED_ICONS }) {
  const Icon = ENDED_ICONS[status];

  return <Icon className="size-3.5" />;
}
