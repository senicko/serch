import { useId, useRef, type ReactNode } from "react";
import type { GroupProps } from "react-resizable-panels";

import { ResizablePanel, ResizablePanelGroup } from "@/components/ui/resizable";
import { useIsMobile } from "@/hooks/use-mobile";

import { useColumnsStore, type ColumnName } from "../-hooks/use-columns-store";
import { ResizableColumn } from "./resizable-column";

const MIN_CONTENT_WIDTH = 240;

interface ColumnLayoutProps {
  /** The name under which the width of the column is saved. */
  name: ColumnName;
  /** Says what the column contains. */
  label: string;
  /** Whether the user cannot resize the column or pull it out at its edge. */
  isEdgeDisabled?: boolean;
  column: ReactNode;
  /** The content beside the column, which may contain another layout. */
  children: ReactNode;
}

/**
 * Puts a column to the left of some content. The user can resize it, collapse it and pull it out again.
 * On narrow screens it lies above the content, unless it is a sidebar that covers the page there.
 */
export function ColumnLayout({
  name,
  label,
  isEdgeDisabled = false,
  column,
  children,
}: ColumnLayoutProps) {
  const columnId = useId();
  const groupRef = useRef<HTMLDivElement>(null);
  const isNarrow = useIsMobile();
  const saveWidth = useColumnsStore((state) => state.saveWidth);

  const handleLayoutChanged: GroupProps["onLayoutChanged"] = (
    percentages,
    { isUserInteraction }
  ) => {
    const percentage = percentages[columnId];

    // A collapsed column gets back the width from before it was dragged to the edge.
    if (isUserInteraction && percentage > 0 && groupRef.current) {
      saveWidth(
        name,
        Math.round((percentage / 100) * groupRef.current.clientWidth)
      );
    }
  };

  return (
    <div className="flex size-full min-w-0 flex-col">
      {isNarrow && column}
      {/* The content stays inside the same panel at every width, so that it keeps its state. */}
      <ResizablePanelGroup
        elementRef={groupRef}
        className="min-h-0 flex-1"
        onLayoutChanged={handleLayoutChanged}
      >
        {!isNarrow && (
          <ResizableColumn
            id={columnId}
            name={name}
            label={label}
            isEdgeDisabled={isEdgeDisabled}
          >
            {column}
          </ResizableColumn>
        )}
        <ResizablePanel
          data-beside-edge={isEdgeDisabled ? undefined : ""}
          minSize={MIN_CONTENT_WIDTH}
        >
          {children}
        </ResizablePanel>
      </ResizablePanelGroup>
    </div>
  );
}
