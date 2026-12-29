import { useState, type KeyboardEvent } from "react";
import { useQuery } from "@tanstack/react-query";

import { DeleteDialog } from "@/components/delete-dialog";
import { SidebarMenu, SidebarMenuSkeleton } from "@/components/ui/sidebar";
import { chatsQueryOptions } from "@/integrations/api/chats/queries";
import type { Chat } from "@/integrations/api/chats/requests";

import { useDeleteChatsMutation } from "../hooks/use-delete-chats-mutation";
import { useChatSelectionStore } from "../store/use-chat-selection-store";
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

/** The chats of a project as sidebar rows, newest first. Holding shift selects several. */
export function ProjectChats({
  projectId,
  isProjectOpen,
  visibleChatIds,
  onChatDeleted,
}: ProjectChatsProps) {
  const [chatsToDelete, setChatsToDelete] = useState<Chat[]>([]);
  const [isDeleting, setIsDeleting] = useState(false);
  const selectedChatIds = useChatSelectionStore(
    (state) => state.selectedChatIds
  );
  const selectRangeTo = useChatSelectionStore((state) => state.selectRangeTo);
  const clearSelection = useChatSelectionStore((state) => state.clearSelection);
  const {
    data: chats,
    error,
    refetch,
  } = useQuery(chatsQueryOptions(projectId));

  const handleDeleted = (deletedChats: Chat[]) => {
    const remainingChats = chatsToDelete.filter(
      (chat) => !deletedChats.includes(chat)
    );

    deletedChats.forEach(onChatDeleted);

    if (remainingChats.length > 0) {
      setChatsToDelete(remainingChats);
    } else {
      setIsDeleting(false);
    }
  };

  const deleteChatsMutation = useDeleteChatsMutation(
    projectId,
    chatsToDelete,
    handleDeleted
  );

  if (!chats) {
    return error ? (
      <SidebarLoadError message={error.message} onRetry={() => refetch()} />
    ) : (
      <SidebarMenuSkeleton />
    );
  }

  const chatIds = chats.map(({ id }) => id);
  const selectedChats = chats.filter(({ id }) => selectedChatIds.includes(id));

  const handleDelete = (deletedChats: Chat[]) => {
    setChatsToDelete(deletedChats);
    setIsDeleting(true);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    // React also reports keys pressed in the menu of a chat, which is elsewhere in the page.
    const isInList = event.currentTarget.contains(event.target as Node);

    if (event.key === "Escape" && isInList) {
      clearSelection();
    }
  };

  return (
    <>
      {chats.length === 0 ? (
        <p className="px-2 py-1.5 text-sm text-muted-foreground">
          No chats yet
        </p>
      ) : (
        <SidebarMenu className="gap-1 select-none" onKeyDown={handleKeyDown}>
          {chats.map((chat) => (
            <ChatSidebarItem
              key={chat.id}
              chat={chat}
              selectedChats={selectedChats}
              isProjectOpen={isProjectOpen}
              isVisible={visibleChatIds.includes(chat.id)}
              onSelectRange={() =>
                selectRangeTo(
                  chat.id,
                  chatIds,
                  chatIds.find((id) => visibleChatIds.includes(id))
                )
              }
              onDelete={handleDelete}
            />
          ))}
        </SidebarMenu>
      )}
      <DeleteDialog
        title={
          chatsToDelete.length > 1
            ? `Delete ${chatsToDelete.length} chats?`
            : "Delete this chat?"
        }
        description={
          chatsToDelete.length > 1
            ? "Their messages are deleted too. This cannot be undone."
            : "Its messages are deleted too. This cannot be undone."
        }
        mutation={deleteChatsMutation}
        isOpen={isDeleting}
        onOpenChange={setIsDeleting}
      />
    </>
  );
}
