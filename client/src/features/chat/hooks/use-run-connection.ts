import { useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";

import { RunAgent } from "@/integrations/agent/run-agent";
import { isRunActive, type Run } from "@/integrations/api/runs/requests";

import { addQueuedRun, receiveRun } from "../receive-run";
import { useLiveRunStore } from "../store/use-live-run-store";

/**
 * Follows the active run of the open chat and keeps it in the live run store.
 * Leaving the chat closes the connection, but the run goes on.
 *
 * @returns A function that starts a run with a question. It resolves once the server has accepted
 * the question, and rejects with ApiError if the server refuses it.
 */
export function useRunConnection(chatId: string, runs: Run[]) {
  const queryClient = useQueryClient();
  const agentRef = useRef<RunAgent | null>(null);
  const activeRunId = runs.findLast(isRunActive)?.id;
  const isFollowed = useLiveRunStore(
    ({ liveRun }) => liveRun?.runId === activeRunId
  );

  useEffect(() => {
    if (activeRunId === undefined || isFollowed) {
      return;
    }

    const agent = new RunAgent({ chatId, runId: activeRunId });

    agentRef.current = agent;
    useLiveRunStore.getState().setLiveRun(activeRunId);

    receiveRun(queryClient, chatId, agent, (onEvent) =>
      agent.follow(onEvent)
    ).catch((error: unknown) => console.error(error));
  }, [queryClient, chatId, activeRunId, isFollowed]);

  useEffect(
    () => () => {
      agentRef.current?.disconnect();
      useLiveRunStore.getState().clearLiveRun();
    },
    []
  );

  return (question: string) =>
    new Promise<void>((resolve, reject) => {
      const agent = new RunAgent({ chatId, runId: crypto.randomUUID() });

      const handleAccepted = () => {
        addQueuedRun(queryClient, chatId, agent.runId, question);
        useLiveRunStore.getState().setLiveRun(agent.runId);
        resolve();
      };

      agentRef.current = agent;

      receiveRun(queryClient, chatId, agent, (onEvent) =>
        agent.start(question, handleAccepted, onEvent)
      ).then(resolve, reject);
    });
}
