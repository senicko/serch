import {
  CircleAlertIcon,
  CircleSlashIcon,
  TelescopeIcon,
  type LucideIcon,
} from "lucide-react";

import { JumpingDots } from "@/components/jumping-dots";
import { TraceIcon, TraceLine, TraceTitle } from "@/components/ui/trace";

import type { ResearcherStep, StepStatus } from "../run-activity";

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

/** The question of a researcher on one line, with its status as an icon. */
export function ResearcherTitle({
  researcher,
}: {
  researcher: ResearcherStep;
}) {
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
