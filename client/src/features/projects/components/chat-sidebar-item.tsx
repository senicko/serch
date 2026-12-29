import { useState } from "react";
import { Link } from "@tanstack/react-router";

import { DeleteDialog } from "@/components/delete-dialog";
import { RenameDeleteMenu } from "@/components/rename-delete-menu";
import { RenameDialog } from "@/components/rename-dialog";
import { DropdownMenuItem } from "@/components/ui/dropdown-menu";
import {
  SidebarMenuAction,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar";
import {
  MAX_CHAT_TITLE_LENGTH,
  type Chat,
} from "@/integrations/api/chats/requests";

import { useDeleteChatsMutation } from "../hooks/use-delete-chats-mutation";
import { useRenameChatMutation } from "../hooks/use-rename-chat-mutation";

interface ChatSidebarItemProps {
  chat: Chat;
  /** Whether the page shows the project of the chat. */
  isProjectOpen: boolean;
  /** Whether the chat is on the screen. */
  isVisible: boolean;
  /** Called when the user wants to select this chat and others. */
  onSelect: () => void;
  onDeleted: () => void;
}

/** A link to a chat, with a menu for selecting, renaming or deleting it. */
export function ChatSidebarItem({
  chat,
  isProjectOpen,
  isVisible,
  onSelect,
  onDeleted,
}: ChatSidebarItemProps) {
  const [isRenaming, setIsRenaming] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const renameChatMutation = useRenameChatMutation(chat.id);
  const deleteChatsMutation = useDeleteChatsMutation(
    chat.project_id,
    [chat],
    onDeleted
  );

  return (
    <SidebarMenuItem>
      <SidebarMenuButton
        isActive={isVisible}
        className="data-active:bg-selected data-active:hover:bg-selected"
        render={
          <Link
            to="/chats/$chatId"
            params={{ chatId: chat.id }}
            // The page stays the same, so going back would otherwise seem to do nothing.
            replace={isProjectOpen}
          />
        }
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
      >
        <DropdownMenuItem onClick={onSelect}>Select</DropdownMenuItem>
      </RenameDeleteMenu>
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
        mutation={deleteChatsMutation}
        isOpen={isDeleting}
        onOpenChange={setIsDeleting}
      />
    </SidebarMenuItem>
  );
}
