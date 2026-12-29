import { useQuery } from "@tanstack/react-query";

import { SidebarMenu, SidebarMenuSkeleton } from "@/components/ui/sidebar";
import { chatsQueryOptions } from "@/integrations/api/chats/queries";
import type { Chat } from "@/integrations/api/chats/requests";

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

/** The chats of a project as sidebar rows, newest first. */
export function ProjectChats({
  projectId,
  isProjectOpen,
  visibleChatIds,
  onChatDeleted,
}: ProjectChatsProps) {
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

  return (
    <SidebarMenu className="gap-1">
      {chats.map((chat) => (
        <ChatSidebarItem
          key={chat.id}
          chat={chat}
          isProjectOpen={isProjectOpen}
          isVisible={visibleChatIds.includes(chat.id)}
          onDeleted={() => onChatDeleted(chat)}
        />
      ))}
    </SidebarMenu>
  );
}
