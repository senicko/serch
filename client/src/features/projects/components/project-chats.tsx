import { useQuery } from "@tanstack/react-query";

import { SidebarMenu, SidebarMenuSkeleton } from "@/components/ui/sidebar";
import { chatsQueryOptions } from "@/integrations/api/chats/queries";

import { ChatSidebarItem } from "./chat-sidebar-item";
import { SidebarLoadError } from "./sidebar-load-error";

interface ProjectChatsProps {
  projectId: string;
  openChatId: string | undefined;
}

/** The chats of a project as sidebar rows, newest first. */
export function ProjectChats({ projectId, openChatId }: ProjectChatsProps) {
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
          isOpen={chat.id === openChatId}
        />
      ))}
    </SidebarMenu>
  );
}
