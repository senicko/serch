import { useEffect, useRef } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { RunAgent } from "@/integrations/agent/run-agent";
import { isRunActive, type Run } from "@/integrations/api/runs/requests";

import { addQueuedRun, receiveRun } from "../receive-run";
import { useLiveRunStore } from "../store/use-live-run-store";

/**
 * Follows the active run of the open chat and keeps it in the live run store.
 * Leaving the chat closes the connection, but the run goes on.
 *
 * @returns The mutation that starts a run with a question. It succeeds once the server has
 * accepted the question, and fails with ApiError if the server refuses it.
 */
export function useRunConnection(chatId: string, runs: Run[]) {
  const queryClient = useQueryClient();
  const agentRef = useRef<RunAgent | null>(null);
  const activeRunId = runs.findLast(isRunActive)?.id;
  const isFollowed = useLiveRunStore(
    ({ liveRun }) => liveRun?.runId === activeRunId
  );

  const sendMutation = useMutation({
    mutationFn: (question: string) =>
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
      }),
  });

  // The run of a question that is being sent may already be in the list. It has its own connection.
  const isConnected = isFollowed || sendMutation.isPending;

  useEffect(() => {
    if (activeRunId === undefined || isConnected) {
      return;
    }

    const agent = new RunAgent({ chatId, runId: activeRunId });

    agentRef.current = agent;
    useLiveRunStore.getState().setLiveRun(activeRunId);

    receiveRun(queryClient, chatId, agent, (onEvent) =>
      agent.follow(onEvent)
    ).catch((error: unknown) => console.error(error));
  }, [queryClient, chatId, activeRunId, isConnected]);

  useEffect(
    () => () => {
      agentRef.current?.disconnect();
      useLiveRunStore.getState().clearLiveRun();
    },
    []
  );

  return sendMutation;
}
