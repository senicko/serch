import type { ReactElement } from "react";

import { SidebarMenuButton } from "@/components/ui/sidebar";

interface ItemLinkProps {
  /** The link, without its content. */
  render: ReactElement;
  /** Whether the row is marked. */
  isActive: boolean;
  /** The name of the item. */
  children: string;
}

/** The row of a project or a chat, which opens it. */
export function ItemLink({ render, isActive, children }: ItemLinkProps) {
  return (
    <SidebarMenuButton
      isActive={isActive}
      // The row stays marked while the pointer is on its menu button or in the menu.
      className="group-hover/menu-item:bg-sidebar-accent group-has-data-popup-open/menu-item:bg-sidebar-accent data-active:bg-selected data-active:hover:bg-selected"
      render={render}
    >
      <span title={children}>{children}</span>
    </SidebarMenuButton>
  );
}
