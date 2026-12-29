import { useState, type PointerEvent } from "react";
import { cn } from "cn";
import { ChevronsRightIcon } from "lucide-react";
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
        // Its margin takes back its width, so the edge of a nested layout can reach the edge of the window.
        "group/edge relative z-20 outline-none",
        isCollapsed
          ? // The strip that reacts to the pointer. Beside an outer line that can be dragged, it starts
            // where the library no longer reacts for that line, which is further away for touch.
            "-mr-2.25 w-2.25 in-data-beside-edge:-mr-3.5 in-data-beside-edge:w-3.5 in-data-beside-edge:translate-x-1.25 pointer-coarse:in-data-beside-edge:translate-x-3.5"
          : "-mr-px w-px bg-border focus-visible:ring-1 focus-visible:ring-ring"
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
    <span
      aria-hidden
      className="pointer-events-none absolute inset-y-0 left-0 w-24 bg-linear-to-r from-ring/45 to-transparent opacity-0 transition-opacity duration-150 group-hover/edge:opacity-100 group-focus-visible/edge:opacity-100 group-data-[separator=active]/edge:opacity-100 in-data-beside-edge:-left-1.25 pointer-coarse:opacity-40 pointer-coarse:in-data-beside-edge:-left-3.5"
    >
      <span
        className="absolute left-3 flex w-max max-w-48 -translate-y-1/2 items-center gap-1 rounded-md border bg-popover py-1 pr-2 pl-1.5 text-xs text-popover-foreground shadow-md"
        style={{
          // It stays inside the window at both ends of the edge.
          top:
            pointerY === undefined
              ? "50%"
              : `clamp(1.25rem, ${pointerY}px, 100% - 1.25rem)`,
        }}
      >
        <ChevronsRightIcon className="size-3.5 shrink-0 text-muted-foreground" />
        <span className="truncate">{label}</span>
      </span>
    </span>
  );
}
