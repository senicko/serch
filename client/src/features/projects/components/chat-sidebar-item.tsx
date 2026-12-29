import { useState, type MouseEvent } from "react";
import { Link } from "@tanstack/react-router";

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

import { useRenameChatMutation } from "../hooks/use-rename-chat-mutation";
import { useChatSelectionStore } from "../store/use-chat-selection-store";

interface ChatSidebarItemProps {
  chat: Chat;
  /** The selected chats of the project, with or without this one. */
  selectedChats: Chat[];
  /** Whether the page shows the project of the chat. */
  isProjectOpen: boolean;
  /** Whether the chat is on the screen. */
  isVisible: boolean;
  /** Called when the user extends the selection to this chat. */
  onSelectRange: () => void;
  /** Called when the user wants to delete this chat, or all selected chats if it is one of them. */
  onDelete: (chats: Chat[]) => void;
}

/** A link to a chat, with a menu whose actions affect all selected chats if this is one of them. */
export function ChatSidebarItem({
  chat,
  selectedChats,
  isProjectOpen,
  isVisible,
  onSelectRange,
  onDelete,
}: ChatSidebarItemProps) {
  const [isRenaming, setIsRenaming] = useState(false);
  const startSelectionAt = useChatSelectionStore((state) => state.startAt);
  const renameChatMutation = useRenameChatMutation(chat.id);

  const isSelected = selectedChats.includes(chat);
  const affectedChats = isSelected ? selectedChats : [chat];
  const areSeveralAffected = affectedChats.length > 1;

  const handleClick = (event: MouseEvent<HTMLElement>) => {
    if (event.shiftKey) {
      // The browser would open a new window.
      event.preventDefault();
      // Safari does not focus a clicked link, but Escape has to reach the list.
      event.currentTarget.focus();
      onSelectRange();
    } else if (!event.metaKey && !event.ctrlKey) {
      startSelectionAt(chat.id);
    }
  };

  return (
    <SidebarMenuItem>
      <SidebarMenuButton
        // The chats on the screen look the same, so they are not marked while others are selected.
        isActive={selectedChats.length > 0 ? isSelected : isVisible}
        // The row stays marked while the pointer is on its actions or in their menu.
        className="group-hover/menu-item:bg-sidebar-accent group-has-data-popup-open/menu-item:bg-sidebar-accent data-active:bg-selected data-active:hover:bg-selected"
        render={
          <Link
            to="/chats/$chatId"
            params={{ chatId: chat.id }}
            // The page stays the same, so going back would otherwise seem to do nothing.
            replace={isProjectOpen}
            onClick={handleClick}
          />
        }
      >
        <span title={chat.title}>{chat.title}</span>
      </SidebarMenuButton>
      <RenameDeleteMenu
        trigger={
          <SidebarMenuAction
            showOnHover
            className="hover:bg-border data-popup-open:bg-border pointer-coarse:opacity-100"
          />
        }
        label={
          areSeveralAffected
            ? `Actions for ${affectedChats.length} selected chats, including ${chat.title}`
            : `Actions for the chat ${chat.title}`
        }
        deleteLabel={
          areSeveralAffected
            ? `Delete ${affectedChats.length} chats`
            : undefined
        }
        onRename={areSeveralAffected ? undefined : () => setIsRenaming(true)}
        onDelete={() => onDelete(affectedChats)}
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
    </SidebarMenuItem>
  );
}
