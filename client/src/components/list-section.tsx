import { useId, type ComponentProps, type ReactNode } from "react";
import { cn } from "cn";
import { PlusIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  SidebarGroup,
  SidebarGroupAction,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarMenuSkeleton,
} from "@/components/ui/sidebar";

interface ListSectionProps {
  title: string;
  /** The button that adds to the list, a `ListSectionAction`. */
  action: ReactNode;
  className?: string;
  children: ReactNode;
}

/** A titled list in a column. The list scrolls by itself if the section has too little space. */
export function ListSection({
  title,
  action,
  className,
  children,
}: ListSectionProps) {
  const titleId = useId();

  return (
    <SidebarGroup
      role="region"
      aria-labelledby={titleId}
      className={cn("min-h-0", className)}
    >
      <SidebarGroupLabel>
        <h2 id={titleId}>{title}</h2>
      </SidebarGroupLabel>
      {action}
      {/* The padding leaves space for the focus rings, which scrolling would cut off. */}
      <SidebarGroupContent className="-mx-2 -mb-2 min-h-0 w-auto overflow-y-auto p-2 pt-0.5">
        {children}
      </SidebarGroupContent>
    </SidebarGroup>
  );
}

interface ListSectionActionProps extends ComponentProps<"button"> {
  /** Names the button, which shows only an icon. */
  label: string;
}

/** The button beside the title of a section, with a plus unless it gets another icon. */
export function ListSectionAction({
  label,
  children,
  ...props
}: ListSectionActionProps) {
  return (
    <SidebarGroupAction
      type="button"
      aria-label={label}
      title={label}
      {...props}
    >
      {children ?? <PlusIcon />}
    </SidebarGroupAction>
  );
}

/** Stands in for a list without items. */
export function ListSectionEmpty({ children }: { children: ReactNode }) {
  return (
    <p className="px-2 py-1.5 text-sm text-muted-foreground">{children}</p>
  );
}

/** Stands in for a list that is loading. */
export function ListSectionSkeleton({ label }: { label: string }) {
  return (
    <div role="status" aria-label={label}>
      {["first", "second", "third"].map((key) => (
        <SidebarMenuSkeleton key={key} />
      ))}
    </div>
  );
}

interface ListSectionErrorProps {
  message: string;
  onRetry: () => void;
}

/** Stands in for a list that could not be loaded. */
export function ListSectionError({ message, onRetry }: ListSectionErrorProps) {
  return (
    <div role="alert" className="flex flex-col items-start gap-1 px-2 py-1">
      <p className="text-xs text-destructive">{message}</p>
      <Button variant="outline" size="xs" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}
