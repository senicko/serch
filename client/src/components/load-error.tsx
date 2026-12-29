import { Button } from "@/components/ui/button";

interface LoadErrorProps {
  message: string;
  /** Left out if trying again would not help. */
  onRetry?: () => void;
}

/** Stands in for a part of a page that could not be loaded. */
export function LoadError({ message, onRetry }: LoadErrorProps) {
  return (
    <div role="alert" className="flex items-center gap-2 p-4 text-sm">
      {message}
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}
