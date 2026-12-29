import type { ReactNode } from "react";

import type { Chat } from "@/integrations/api/chats/requests";

import { useStartChatMutation } from "../hooks/use-start-chat-mutation";
import { PromptForm } from "./prompt-form";

interface NewChatProps {
  projectId: string;
  /** Controls for how the question is asked, shown below the input. */
  options?: ReactNode;
  /** Opens the chat once it exists. */
  onStarted: (chat: Chat) => void | Promise<void>;
}

/** Asks for the first question of a chat, which creates the chat. */
export function NewChat({ projectId, options, onStarted }: NewChatProps) {
  const startChatMutation = useStartChatMutation(projectId, onStarted);

  return (
    <div className="flex flex-col gap-6">
      <h2 className="text-center text-2xl font-medium text-balance">
        What do you want to find out?
      </h2>
      <PromptForm sendMutation={startChatMutation} isLarge options={options} />
    </div>
  );
}
