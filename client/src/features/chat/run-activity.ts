import {
  contentToText,
  EventType,
  type AGUIEvent,
  type SubagentErrorEvent,
} from "@ag-ui/core";

import type { RunStatus } from "@/integrations/api/runs/requests";

/** A stopped step was still running when its run or researcher ended. */
export type StepStatus = "running" | "done" | "failed" | "stopped";

interface StepFields {
  id: string;
  status: StepStatus;
}

export interface ThinkingStep extends StepFields {
  type: "thinking";
  text: string;
}

export interface TextStep extends StepFields {
  type: "text";
  text: string;
  /** IDs of the chunks that the text cites, known once it is complete. */
  citations?: string[];
}

export interface ToolCallStep extends StepFields {
  type: "tool-call";
  /** The message of the model that contains the call, the same for all that run in parallel. */
  messageId?: string;
  name: string;
  /** The arguments as the model wrote them, usually JSON. */
  input: string;
  /** What the tool returned or why it failed. */
  result?: string;
}

/** A researcher, in the place and with the ID of the tool call that started it. */
export interface ResearcherStep extends StepFields {
  type: "researcher";
  /** The message of the model that started the researcher, the same for all that work in parallel. */
  messageId?: string;
  subagentRunId: string;
  question: string;
  steps: Step[];
  /** Why the researcher failed. */
  error?: string;
}

export type Step = ThinkingStep | TextStep | ToolCallStep | ResearcherStep;

/** Something that a model started and waits for. */
export type CallStep = ToolCallStep | ResearcherStep;

/** The calls that a model made with one message, so that they run in parallel. */
export interface CallGroup {
  type: "call-group";
  id: string;
  calls: CallStep[];
}

/** What the events of a run have told so far. */
export interface RunActivity {
  status: RunStatus;
  /** Why the run failed. */
  errorCode?: string;
  /** In the order in which they started. */
  steps: Step[];
}

/** The activity of a run that has not sent any events. */
export const QUEUED_ACTIVITY: RunActivity = { status: "queued", steps: [] };

const DISCARDED_KEY = "serch.discarded";
const IS_ERROR_KEY = "serch.isError";
const CITATIONS_KEY = "serch.citations";

/** The status of a run by the outcome in its last event. */
const END_STATUSES = {
  success: "completed",
  cancelled: "cancelled",
  interrupt: "interrupted",
} as const satisfies Record<string, RunStatus>;

/** The code of a researcher that ended because its run did. */
const STOPPED_CODE = "stopped";

/** Returns the activity of a run after one more event. */
export function reduceRunEvent(
  activity: RunActivity,
  event: AGUIEvent
): RunActivity {
  switch (event.type) {
    // Every connection begins with this event and then repeats what an earlier one has sent.
    case EventType.RUN_STARTED:
      return { status: "running", steps: [] };

    case EventType.RUN_FINISHED:
      return {
        status: END_STATUSES[event.outcome?.type ?? "success"],
        steps: stopRunningSteps(activity.steps),
      };

    case EventType.RUN_ERROR:
      return {
        status: "failed",
        errorCode: event.code,
        steps: stopRunningSteps(activity.steps),
      };

    default:
      return { ...activity, steps: reduceSteps(activity.steps, event) };
  }
}

/** Returns the activity of a run after all of the given events. */
export function getRunActivity(events: AGUIEvent[]): RunActivity {
  return events.reduce(reduceRunEvent, QUEUED_ACTIVITY);
}

/**
 * Separates the answer from the steps that led to it.
 *
 * @returns The last text as the answer, unless a tool call or researcher came after it.
 */
export function splitAnswer(steps: Step[]): {
  steps: Step[];
  answer?: TextStep;
} {
  const answer = steps.findLast((step) => step.type !== "thinking");

  return answer?.type === "text"
    ? { steps: steps.filter((step) => step !== answer), answer }
    : { steps };
}

/**
 * Joins calls that run in parallel into groups, each in the place of its first call.
 *
 * @returns The steps with a group for every researcher, and for tool calls that are not alone.
 */
export function groupParallelCalls(
  steps: Step[]
): (Exclude<Step, ResearcherStep> | CallGroup)[] {
  const calls = steps.filter(isCall);

  return steps.flatMap((step) => {
    if (!isCall(step)) {
      return step;
    }

    const id = getCallGroupId(step);
    const parallelCalls = calls.filter((call) => getCallGroupId(call) === id);

    if (step.type === "tool-call" && parallelCalls.length === 1) {
      return step;
    }

    return step === parallelCalls[0]
      ? { type: "call-group", id, calls: parallelCalls }
      : [];
  });
}

function isCall(step: Step): step is CallStep {
  return step.type === "tool-call" || step.type === "researcher";
}

function getCallGroupId({ messageId, id }: CallStep): string {
  // A text of the same message already has the ID of the message.
  return `calls-${messageId ?? id}`;
}

function reduceSteps(steps: Step[], event: AGUIEvent): Step[] {
  switch (event.type) {
    case EventType.SUBAGENT_STARTED: {
      const id = event.parentToolCallId ?? event.subagentRunId;
      const earlierStep = steps.find((step) => step.id === id);

      return putStep(steps, {
        type: "researcher",
        id,
        status: "running",
        messageId:
          earlierStep && "messageId" in earlierStep
            ? earlierStep.messageId
            : undefined,
        subagentRunId: event.subagentRunId,
        question: event.description ?? "",
        // After a crash the next attempt goes on where the last one was, without repeating it.
        steps: earlierStep?.type === "researcher" ? earlierStep.steps : [],
      });
    }

    case EventType.SUBAGENT_FINISHED:
      return updateResearcher(steps, event.subagentRunId, (researcher) => ({
        ...researcher,
        status: "done",
        steps: stopRunningSteps(researcher.steps),
      }));

    case EventType.SUBAGENT_ERROR:
      return updateResearcher(steps, event.subagentRunId, (researcher) =>
        failResearcher(researcher, event)
      );

    default: {
      const subagentRunId = getSubagentRunId(event);

      return subagentRunId === undefined
        ? reduceOwnSteps(steps, event)
        : updateResearcher(steps, subagentRunId, (researcher) => ({
            ...researcher,
            steps: reduceOwnSteps(researcher.steps, event),
          }));
    }
  }
}

/** Returns which researcher caused an event, or undefined if the coordinator did. */
function getSubagentRunId(event: AGUIEvent): string | undefined {
  return "subagentRunId" in event ? event.subagentRunId : undefined;
}

/** Applies an event to the steps of the agent that caused it. */
function reduceOwnSteps(steps: Step[], event: AGUIEvent): Step[] {
  switch (event.type) {
    case EventType.REASONING_MESSAGE_START:
      return putStep(steps, {
        type: "thinking",
        id: event.messageId,
        status: "running",
        text: "",
      });

    case EventType.TEXT_MESSAGE_START:
      return putStep(steps, {
        type: "text",
        id: event.messageId,
        status: "running",
        text: "",
      });

    case EventType.REASONING_MESSAGE_CONTENT:
    case EventType.TEXT_MESSAGE_CONTENT:
      return updateStep(steps, event.messageId, (step) =>
        "text" in step ? { ...step, text: step.text + event.delta } : step
      );

    case EventType.REASONING_MESSAGE_END:
    case EventType.REASONING_END:
      return isDiscarded(event)
        ? removeStep(steps, event.messageId)
        : updateStep(steps, event.messageId, (step) => ({
            ...step,
            status: "done",
          }));

    case EventType.TEXT_MESSAGE_END:
      return isDiscarded(event)
        ? removeStep(steps, event.messageId)
        : updateStep(steps, event.messageId, (step) => ({
            ...step,
            status: "done",
            citations: event.metadata?.[CITATIONS_KEY] as string[] | undefined,
          }));

    case EventType.TOOL_CALL_START:
      return putStep(steps, {
        type: "tool-call",
        id: event.toolCallId,
        status: "running",
        messageId: event.parentMessageId,
        name: event.toolCallName,
        input: "",
      });

    case EventType.TOOL_CALL_ARGS:
      return updateStep(steps, event.toolCallId, (step) =>
        step.type === "tool-call"
          ? { ...step, input: step.input + event.delta }
          : step
      );

    case EventType.TOOL_CALL_END:
      return isDiscarded(event) ? removeStep(steps, event.toolCallId) : steps;

    case EventType.TOOL_CALL_RESULT:
      return updateStep(steps, event.toolCallId, (step) =>
        step.type === "tool-call"
          ? {
              ...step,
              status: event.metadata?.[IS_ERROR_KEY] ? "failed" : "done",
              result: contentToText(event.content),
            }
          : step
      );

    default:
      return steps;
  }
}

/** Adds a step, or replaces the one with the same ID. */
function putStep(steps: Step[], step: Step): Step[] {
  return steps.some(({ id }) => id === step.id)
    ? updateStep(steps, step.id, () => step)
    : [...steps, step];
}

function updateStep(
  steps: Step[],
  id: string,
  update: (step: Step) => Step
): Step[] {
  return steps.map((step) => (step.id === id ? update(step) : step));
}

function removeStep(steps: Step[], id: string): Step[] {
  return steps.filter((step) => step.id !== id);
}

function updateResearcher(
  steps: Step[],
  subagentRunId: string,
  update: (researcher: ResearcherStep) => ResearcherStep
): Step[] {
  return steps.map((step) =>
    step.type === "researcher" && step.subagentRunId === subagentRunId
      ? update(step)
      : step
  );
}

function failResearcher(
  researcher: ResearcherStep,
  { code, message }: SubagentErrorEvent
): ResearcherStep {
  const steps = stopRunningSteps(researcher.steps);

  return code === STOPPED_CODE
    ? { ...researcher, status: "stopped", steps }
    : { ...researcher, status: "failed", error: message, steps };
}

function stopRunningSteps(steps: Step[]): Step[] {
  return steps.map((step) => {
    const status = step.status === "running" ? "stopped" : step.status;

    return step.type === "researcher"
      ? { ...step, status, steps: stopRunningSteps(step.steps) }
      : { ...step, status };
  });
}

function isDiscarded({ metadata }: AGUIEvent): boolean {
  return metadata?.[DISCARDED_KEY] === true;
}
