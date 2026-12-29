import { useState, type PointerEvent } from "react";
import { cn } from "cn";
import { Separator } from "react-resizable-panels";

interface ColumnEdgeProps {
  /** Says what the column contains. */
  label: string;
  isCollapsed: boolean;
  isDisabled: boolean;
  /** Called when the user clicks the edge of a collapsed column. */
  onExpand: () => void;
}

/** The line at which a column is resized. If the column is collapsed, it glows near the pointer and can be clicked. */
export function ColumnEdge({
  label,
  isCollapsed,
  isDisabled,
  onExpand,
}: ColumnEdgeProps) {
  const [pointerY, setPointerY] = useState<number>();
  const canExpand = isCollapsed && !isDisabled;

  const handlePointerMove = (event: PointerEvent<HTMLElement>) => {
    const { top } = event.currentTarget.getBoundingClientRect();

    setPointerY(event.clientY - top);
  };

  return (
    <Separator
      data-slot="resizable-handle"
      aria-label={`Width of the column ${label}`}
      // It would return to the width that the column had when the page was loaded.
      disableDoubleClick
      disabled={isDisabled}
      onPointerMove={canExpand ? handlePointerMove : undefined}
      onClick={canExpand ? onExpand : undefined}
      className={cn(
        // It never takes space, so the edge of a nested layout can reach the edge of the window.
        "group/edge relative z-20 w-0 outline-none",
        isCollapsed
          ? // Beside an outer line that can be dragged, it moves away from that line.
            "in-data-beside-edge:translate-x-2.5 pointer-coarse:in-data-beside-edge:translate-x-5"
          : "-mr-px border-l focus-visible:ring-1 focus-visible:ring-ring"
      )}
    >
      {canExpand && <CollapsedEdge label={label} pointerY={pointerY} />}
    </Separator>
  );
}

interface CollapsedEdgeProps {
  label: string;
  /** How far the pointer is from the top, left out until it was on the edge. */
  pointerY?: number;
}

/** Marks the place from which a collapsed column can be pulled out, with its label beside the pointer. */
function CollapsedEdge({ label, pointerY }: CollapsedEdgeProps) {
  return (
    <>
      {/* The library reacts to this distance from the line. This keeps the press from what is below. */}
      <span className="absolute inset-y-0 left-1/2 w-2.5 -translate-x-1/2 pointer-coarse:w-5" />
      <span
        aria-hidden
        className="pointer-events-none absolute inset-y-0 left-0 w-24 bg-linear-to-r from-ring/45 to-transparent opacity-0 transition-opacity duration-150 group-hover/edge:opacity-100 group-focus-visible/edge:opacity-100 group-data-[separator=active]/edge:opacity-100 in-data-beside-edge:-left-2.5 pointer-coarse:opacity-40 pointer-coarse:in-data-beside-edge:-left-5"
      >
        <span
          className="absolute left-3 w-max max-w-48 -translate-y-1/2 truncate rounded-md border bg-popover px-2 py-1 text-xs text-popover-foreground shadow-md"
          style={{
            // It stays inside the window at both ends of the edge.
            top:
              pointerY === undefined
                ? "50%"
                : `clamp(1.25rem, ${pointerY}px, 100% - 1.25rem)`,
          }}
        >
          {label}
        </span>
      </span>
    </>
  );
}
