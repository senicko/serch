import { useState } from "react";
import { useQuery } from "@tanstack/react-query";

import { SidebarMenu, SidebarMenuSkeleton } from "@/components/ui/sidebar";
import { chatsQueryOptions } from "@/integrations/api/chats/queries";
import type { Chat } from "@/integrations/api/chats/requests";

import { ChatSelection } from "./chat-selection";
import { ChatSidebarItem } from "./chat-sidebar-item";
import { SidebarLoadError } from "./sidebar-load-error";

interface ProjectChatsProps {
  projectId: string;
  /** Whether the page shows the project. */
  isProjectOpen: boolean;
  /** The chats that are on the screen. */
  visibleChatIds: string[];
  onChatDeleted: (chat: Chat) => void;
}

/** The chats of a project as sidebar rows, newest first. Several can be selected and deleted. */
export function ProjectChats({
  projectId,
  isProjectOpen,
  visibleChatIds,
  onChatDeleted,
}: ProjectChatsProps) {
  /** The chat that started the selection, while the user selects chats. */
  const [firstSelectedChatId, setFirstSelectedChatId] = useState<string>();
  const {
    data: chats,
    error,
    refetch,
  } = useQuery(chatsQueryOptions(projectId));

  if (!chats) {
    return error ? (
      <SidebarLoadError message={error.message} onRetry={() => refetch()} />
    ) : (
      <SidebarMenuSkeleton />
    );
  }

  if (chats.length === 0) {
    return (
      <p className="px-2 py-1.5 text-sm text-muted-foreground">No chats yet</p>
    );
  }

  if (firstSelectedChatId) {
    return (
      <ChatSelection
        projectId={projectId}
        chats={chats}
        initialChatId={firstSelectedChatId}
        onChatDeleted={onChatDeleted}
        onClose={() => setFirstSelectedChatId(undefined)}
      />
    );
  }

  return (
    <SidebarMenu className="gap-1">
      {chats.map((chat) => (
        <ChatSidebarItem
          key={chat.id}
          chat={chat}
          isProjectOpen={isProjectOpen}
          isVisible={visibleChatIds.includes(chat.id)}
          onSelect={() => setFirstSelectedChatId(chat.id)}
          onDeleted={() => onChatDeleted(chat)}
        />
      ))}
    </SidebarMenu>
  );
}
