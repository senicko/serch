import { RunAgent } from "@/integrations/agent/run-agent";
import { api } from "@/integrations/api";

export type RunStatus =
  | "queued"
  | "running"
  | "completed"
  | "interrupted"
  | "cancelled"
  | "failed";

/** A stored message in the AG-UI format. */
export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  /** Left out if the message cites nothing. */
  metadata?: {
    /** IDs of the chunks that the message cites. */
    "serch.citations"?: string[];
  };
}

/** The work on one question. */
export interface Run {
  id: string;
  status: RunStatus;
  /** Why the run failed, null for any other status. */
  error_code: string | null;
  created_at: string;
  /** The question, followed by the answer if the run completed. */
  messages: Message[];
}

/** Whether a run is waiting for a worker or being worked on. */
export function isRunActive(run: Run): boolean {
  return run.status === "queued" || run.status === "running";
}

/** The runs of a chat, oldest first. */
export const listRuns = (chatId: string) =>
  api
    .request<{ runs: Run[] }>("GET", `/chats/${chatId}/runs`)
    .then((answer) => answer.runs);

/** Every event of a run from the first to the last, once the run has ended. */
export const listRunEvents = (chatId: string, runId: string) =>
  new RunAgent({ chatId, runId }).follow();

/** Asks for a run to end, without waiting until it has ended. */
export const cancelRun = (runId: string) =>
  api.request<void>("POST", `/runs/${runId}/cancel`);
