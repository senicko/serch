import { cn } from "cn";
import { Separator } from "react-resizable-panels";

interface ColumnEdgeProps {
  /** Says what the column contains. */
  label: string;
  isCollapsed: boolean;
}

/** The line at which a column is resized. If the column is collapsed, it glows near the pointer. */
export function ColumnEdge({ label, isCollapsed }: ColumnEdgeProps) {
  return (
    <Separator
      data-slot="resizable-handle"
      aria-label={`Width of the column ${label}`}
      // It would return to the width that the column had when the page was loaded.
      disableDoubleClick
      className={cn(
        "group/edge relative z-20 w-px outline-none",
        isCollapsed
          ? // In a nested layout it lies beside the outer line, so that each can be dragged alone.
            "in-data-[slot=column-content]:translate-x-2.5 pointer-coarse:in-data-[slot=column-content]:translate-x-5"
          : "bg-border focus-visible:ring-1 focus-visible:ring-ring"
      )}
    >
      {isCollapsed && <CollapsedEdge label={label} />}
    </Separator>
  );
}

/** Marks the place from which a collapsed column can be pulled out. */
function CollapsedEdge({ label }: { label: string }) {
  return (
    <>
      {/* The library reacts to this distance from the line. This keeps the press from what is below. */}
      <span className="absolute inset-y-0 left-1/2 w-2.5 -translate-x-1/2 pointer-coarse:w-5" />
      <span
        aria-hidden
        className="pointer-events-none absolute inset-y-0 left-0 flex w-24 items-center bg-linear-to-r from-ring/45 to-transparent pl-3 opacity-0 transition-opacity duration-150 group-focus-visible/edge:opacity-100 group-data-[separator=active]/edge:opacity-100 group-data-[separator=hover]/edge:opacity-100 in-data-[slot=column-content]:-left-2.5 pointer-coarse:opacity-40 pointer-coarse:in-data-[slot=column-content]:-left-5"
      >
        <span className="max-w-48 truncate rounded-md border bg-popover px-2 py-1 text-xs text-popover-foreground shadow-md">
          {label}
        </span>
      </span>
    </>
  );
}
