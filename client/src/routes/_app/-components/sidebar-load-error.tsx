import { Button } from "@/components/ui/button";

interface SidebarLoadErrorProps {
  message: string;
  onRetry: () => void;
}

/** Stands in for a part of the sidebar that could not be loaded. */
export function SidebarLoadError({ message, onRetry }: SidebarLoadErrorProps) {
  return (
    <div role="alert" className="flex flex-col items-start gap-1 px-2 py-1">
      <p className="text-xs text-destructive">{message}</p>
      <Button variant="outline" size="xs" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}
