import type { ReactElement, ReactNode } from "react";
import { EllipsisIcon } from "lucide-react";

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
  /** Leave this out for something that cannot be renamed, such as several items at once. */
  onRename?: () => void;
  onDelete: () => void;
  /** Says what is deleted if it is not obvious. */
  deleteLabel?: string;
  /** Menu items shown above the others. */
  children?: ReactNode;
}

/** A "..." button with a menu for renaming or deleting something. */
export function RenameDeleteMenu({
  trigger,
  label,
  onRename,
  onDelete,
  deleteLabel = "Delete",
  children,
}: RenameDeleteMenuProps) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={trigger} aria-label={label}>
        <EllipsisIcon />
      </DropdownMenuTrigger>
      <DropdownMenuContent className="w-auto p-1.5 *:data-[slot=dropdown-menu-item]:px-2.5 *:data-[slot=dropdown-menu-item]:py-1.5">
        {children}
        {onRename && (
          <DropdownMenuItem onClick={onRename}>Rename</DropdownMenuItem>
        )}
        <DropdownMenuItem variant="destructive" onClick={onDelete}>
          {deleteLabel}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
