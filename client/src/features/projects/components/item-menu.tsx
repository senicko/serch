import type { ComponentProps } from "react";

import { RenameDeleteMenu } from "@/components/rename-delete-menu";
import { SidebarMenuAction } from "@/components/ui/sidebar";

/** The menu of a project or a chat, whose button appears while the pointer is on the row. */
export function ItemMenu(
  props: Omit<ComponentProps<typeof RenameDeleteMenu>, "trigger">
) {
  return (
    <RenameDeleteMenu
      trigger={
        <SidebarMenuAction
          showOnHover
          className="hover:bg-border data-popup-open:bg-border pointer-coarse:opacity-100"
        />
      }
      {...props}
    />
  );
}
