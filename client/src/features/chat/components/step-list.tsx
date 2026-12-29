import {
  BrainIcon,
  MessageSquareTextIcon,
  TelescopeIcon,
  WrenchIcon,
  type LucideIcon,
} from "lucide-react";

import { CodeBlock } from "@/components/code-block";
import { Markdown } from "@/components/markdown";
import {
  Trace,
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@/components/ui/trace";

import {
  splitAnswer,
  type ResearcherStep,
  type Step,
  type StepStatus,
  type TextStep,
  type ThinkingStep,
  type ToolCallStep,
} from "../run-activity";
import { CitedMarkdown } from "./cited-markdown";

interface StepListProps {
  steps: Step[];
  /** Called when the user opens or closes a step, at any depth. */
  onToggle: () => void;
}

/** Shows what an agent did, with one line for each step that opens to its details. */
export function StepList({ steps, onToggle }: StepListProps) {
  return (
    <Trace className="gap-3">
      {steps.map((step) => {
        switch (step.type) {
          case "thinking":
            return (
              <ThinkingLine key={step.id} step={step} onToggle={onToggle} />
            );
          case "text":
            return <TextLine key={step.id} step={step} onToggle={onToggle} />;
          case "tool-call":
            return (
              <ToolCallLine key={step.id} step={step} onToggle={onToggle} />
            );
          case "researcher":
            return (
              <ResearcherLine key={step.id} step={step} onToggle={onToggle} />
            );
        }
      })}
    </Trace>
  );
}

interface StepLineProps<T extends Step> {
  step: T;
  onToggle: () => void;
}

function ThinkingLine({ step, onToggle }: StepLineProps<ThinkingStep>) {
  const line = (
    <StepTitle
      icon={BrainIcon}
      status={step.status}
      title={step.status === "running" ? "Thinking" : "Thought"}
    />
  );

  if (step.text === "") {
    return line;
  }

  return (
    <TraceCollapsible onOpenChange={onToggle}>
      <TraceCollapsibleTrigger>{line}</TraceCollapsibleTrigger>
      <TraceCollapsibleContent>
        <Markdown isCompact markdown={step.text} />
      </TraceCollapsibleContent>
    </TraceCollapsible>
  );
}

function TextLine({ step, onToggle }: StepLineProps<TextStep>) {
  return (
    <TraceCollapsible onOpenChange={onToggle}>
      <TraceCollapsibleTrigger>
        <StepTitle
          icon={MessageSquareTextIcon}
          status={step.status}
          title={step.status === "running" ? "Writing a note" : "Wrote a note"}
        />
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent>
        <CitedMarkdown
          isCompact
          markdown={step.text}
          citations={step.citations}
        />
      </TraceCollapsibleContent>
    </TraceCollapsible>
  );
}

const TOOL_CALL_VERBS: Record<StepStatus, string> = {
  running: "Using",
  done: "Used",
  failed: "Failed to use",
  stopped: "Stopped using",
};

function ToolCallLine({ step, onToggle }: StepLineProps<ToolCallStep>) {
  const line = (
    <StepTitle
      icon={WrenchIcon}
      status={step.status}
      title={`${TOOL_CALL_VERBS[step.status]} ${step.name.replaceAll("_", " ")}`}
    />
  );

  if (step.status === "running") {
    return line;
  }

  return (
    <TraceCollapsible onOpenChange={onToggle}>
      <TraceCollapsibleTrigger>{line}</TraceCollapsibleTrigger>
      <TraceCollapsibleContent className="flex flex-col gap-2">
        <ToolText title="Input" text={step.input} />
        {step.result !== undefined && (
          <ToolText
            title={step.status === "failed" ? "Error" : "Result"}
            text={step.result}
          />
        )}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  );
}

const RESEARCHER_VERBS: Record<StepStatus, string> = {
  running: "Researching",
  done: "Researched",
  failed: "Failed to research",
  stopped: "Stopped researching",
};

function ResearcherLine({ step, onToggle }: StepLineProps<ResearcherStep>) {
  const { steps, answer } = splitAnswer(step.steps);

  return (
    <TraceCollapsible onOpenChange={onToggle}>
      <TraceCollapsibleTrigger>
        <StepTitle
          icon={TelescopeIcon}
          status={step.status}
          title={`${RESEARCHER_VERBS[step.status]}: ${step.question}`}
        />
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent keepMounted className="flex flex-col gap-3">
        <p className="text-[13px]/5 text-muted-foreground">{step.question}</p>
        {steps.length > 0 && <StepList steps={steps} onToggle={onToggle} />}
        {answer && (
          <CitedMarkdown
            isCompact
            markdown={answer.text}
            citations={answer.citations}
          />
        )}
        {step.error && (
          <p className="text-[13px]/5 text-destructive">{step.error}</p>
        )}
      </TraceCollapsibleContent>
    </TraceCollapsible>
  );
}

const TRACE_STATUSES: Record<StepStatus, "running" | "error" | undefined> = {
  running: "running",
  done: undefined,
  failed: "error",
  stopped: undefined,
};

interface StepTitleProps {
  icon: LucideIcon;
  status: StepStatus;
  title: string;
}

function StepTitle({ icon: Icon, status, title }: StepTitleProps) {
  return (
    <TraceLine status={TRACE_STATUSES[status]}>
      <TraceIcon>
        <Icon className="size-3.5" />
      </TraceIcon>
      <TraceTitle>{title}</TraceTitle>
    </TraceLine>
  );
}

/** Shows what went into or came out of a tool, with JSON indented. */
function ToolText({ title, text }: { title: string; text: string }) {
  const json = formatJson(text);

  return (
    <CodeBlock
      isCompact
      title={title}
      code={json ?? text}
      language={json === undefined ? "" : "json"}
    />
  );
}

/** Returns indented JSON, or undefined if the text is not a JSON object or array. */
function formatJson(text: string): string | undefined {
  try {
    const value: unknown = JSON.parse(text);

    return typeof value === "object" && value !== null
      ? JSON.stringify(value, null, 2)
      : undefined;
  } catch {
    return undefined;
  }
}
