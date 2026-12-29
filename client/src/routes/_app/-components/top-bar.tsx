import type { ReactNode } from "react";
import { cn } from "cn";

import { SidebarTrigger } from "@/components/ui/sidebar";

interface TopBarProps {
  /** The title of the page, left out if the page could not be loaded. */
  title?: string;
  /** Buttons that act on what the page shows. */
  actions?: ReactNode;
  className?: string;
}

/** The bar at the top of a page, with the button that shows and hides the sidebar. */
export function TopBar({ title, actions, className }: TopBarProps) {
  return (
    <header
      className={cn(
        "sticky top-0 z-10 flex h-12.25 shrink-0 items-center gap-2 border-b bg-background px-2",
        className
      )}
    >
      <SidebarTrigger />
      {title && (
        <h1 title={title} className="min-w-0 truncate text-sm font-medium">
          {title}
        </h1>
      )}
      {actions && <div className="ml-auto shrink-0">{actions}</div>}
    </header>
  );
}
