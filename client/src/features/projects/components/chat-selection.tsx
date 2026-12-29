import { useState } from "react";
import { XIcon } from "lucide-react";

import { DeleteDialog } from "@/components/delete-dialog";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import {
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar";
import type { Chat } from "@/integrations/api/chats/requests";

import { useDeleteChatsMutation } from "../hooks/use-delete-chats-mutation";

interface ChatSelectionProps {
  projectId: string;
  /** Every chat of the project. */
  chats: Chat[];
  /** The chat that is selected at first. */
  initialChatId: string;
  onChatDeleted: (chat: Chat) => void;
  onClose: () => void;
}

/** The chats of a project as sidebar rows with checkboxes, for deleting several at once. */
export function ChatSelection({
  projectId,
  chats,
  initialChatId,
  onChatDeleted,
  onClose,
}: ChatSelectionProps) {
  const [selectedChatIds, setSelectedChatIds] = useState([initialChatId]);
  const [isDeleting, setIsDeleting] = useState(false);

  const selectedChats = chats.filter(({ id }) => selectedChatIds.includes(id));
  const selectedChatsLabel =
    selectedChats.length === 1 ? "1 chat" : `${selectedChats.length} chats`;

  const handleDeleted = (deletedChats: Chat[]) => {
    deletedChats.forEach(onChatDeleted);

    if (deletedChats.length === selectedChats.length) {
      onClose();
    }
  };

  const deleteChatsMutation = useDeleteChatsMutation(
    projectId,
    selectedChats,
    handleDeleted
  );

  const handleAllSelectedChange = (areAllSelected: boolean) =>
    setSelectedChatIds(areAllSelected ? chats.map(({ id }) => id) : []);

  const handleSelectedChange = (chatId: string, isSelected: boolean) =>
    setSelectedChatIds((chatIds) =>
      isSelected
        ? [...chatIds, chatId]
        : chatIds.filter((selectedId) => selectedId !== chatId)
    );

  return (
    <>
      <div className="flex items-center gap-1 pr-1 pb-1">
        <SidebarMenuButton
          className="w-auto min-w-0 flex-1 font-normal"
          render={<Label />}
        >
          <Checkbox
            checked={selectedChats.length === chats.length}
            onCheckedChange={handleAllSelectedChange}
          />
          <span>Select all</span>
        </SidebarMenuButton>
        <Button
          variant="destructive"
          size="xs"
          aria-label={`Delete ${selectedChatsLabel}`}
          disabled={selectedChats.length === 0}
          onClick={() => setIsDeleting(true)}
        >
          Delete {selectedChats.length}
        </Button>
        <Button
          variant="ghost"
          size="icon-xs"
          aria-label="Stop selecting chats"
          onClick={onClose}
        >
          <XIcon />
        </Button>
      </div>
      <SidebarMenu className="gap-1">
        {chats.map(({ id, title }) => (
          <SidebarMenuItem key={id}>
            <SidebarMenuButton className="font-normal" render={<Label />}>
              <Checkbox
                checked={selectedChatIds.includes(id)}
                onCheckedChange={(isSelected) =>
                  handleSelectedChange(id, isSelected)
                }
              />
              <span title={title}>{title}</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        ))}
      </SidebarMenu>
      <DeleteDialog
        title={`Delete ${selectedChatsLabel}?`}
        description="The messages are deleted too. This cannot be undone."
        mutation={deleteChatsMutation}
        isOpen={isDeleting}
        onOpenChange={setIsDeleting}
      />
    </>
  );
}
