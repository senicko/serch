import type { ReactElement } from "react";
import { EllipsisIcon, PencilIcon, Trash2Icon } from "lucide-react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

interface RenameDeleteMenuProps {
  /** The button that opens the menu, without its content. */
  trigger: ReactElement;
  /** Names the button for screen readers. */
  label: string;
  onRename: () => void;
  onDelete: () => void;
}

/** A "..." button with a menu for renaming or deleting something. */
export function RenameDeleteMenu({
  trigger,
  label,
  onRename,
  onDelete,
}: RenameDeleteMenuProps) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={trigger} aria-label={label}>
        <EllipsisIcon />
      </DropdownMenuTrigger>
      <DropdownMenuContent className="w-auto">
        <DropdownMenuItem onClick={onRename}>
          <PencilIcon />
          Rename
        </DropdownMenuItem>
        <DropdownMenuItem variant="destructive" onClick={onDelete}>
          <Trash2Icon />
          Delete
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
