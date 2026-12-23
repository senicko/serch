import { useState } from "react";
import { Link } from "@tanstack/react-router";

import { DeleteDialog } from "@/components/delete-dialog";
import { RenameDeleteMenu } from "@/components/rename-delete-menu";
import { RenameDialog } from "@/components/rename-dialog";
import {
  SidebarMenuAction,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar";
import {
  MAX_CHAT_TITLE_LENGTH,
  type Chat,
} from "@/integrations/api/chats/requests";

import { useDeleteChatMutation } from "../hooks/use-delete-chat-mutation";
import { useRenameChatMutation } from "../hooks/use-rename-chat-mutation";

interface ChatSidebarItemProps {
  chat: Chat;
  /** Whether the page shows this chat. */
  isOpen: boolean;
}

/** A link to a chat, with a menu for renaming or deleting it. */
export function ChatSidebarItem({ chat, isOpen }: ChatSidebarItemProps) {
  const [isRenaming, setIsRenaming] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const renameChatMutation = useRenameChatMutation(chat.id);
  const deleteChatMutation = useDeleteChatMutation(chat);

  return (
    <SidebarMenuItem>
      <SidebarMenuButton
        isActive={isOpen}
        className="data-active:bg-sidebar-border data-active:hover:bg-sidebar-border"
        render={<Link to="/chats/$chatId" params={{ chatId: chat.id }} />}
      >
        <span title={chat.title}>{chat.title}</span>
      </SidebarMenuButton>
      <RenameDeleteMenu
        trigger={
          <SidebarMenuAction
            showOnHover
            className="pointer-coarse:opacity-100"
          />
        }
        label={`Actions for the chat ${chat.title}`}
        onRename={() => setIsRenaming(true)}
        onDelete={() => setIsDeleting(true)}
      />
      <RenameDialog
        title="Rename chat"
        label="Title"
        currentName={chat.title}
        maxLength={MAX_CHAT_TITLE_LENGTH}
        mutation={renameChatMutation}
        isOpen={isRenaming}
        onOpenChange={setIsRenaming}
      />
      <DeleteDialog
        title="Delete this chat?"
        description="Its messages are deleted too. This cannot be undone."
        mutation={deleteChatMutation}
        isOpen={isDeleting}
        onOpenChange={setIsDeleting}
      />
    </SidebarMenuItem>
  );
}
