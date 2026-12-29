import { useEffect, useState, type ReactNode } from "react";
import { usePanelRef } from "react-resizable-panels";

import { ResizablePanel } from "@/components/ui/resizable";

import {
  useColumnsStore,
  type Column,
  type ColumnName,
} from "../-hooks/use-columns-store";
import { ColumnEdge } from "./column-edge";

const MIN_WIDTH = 200;
const MAX_WIDTH = 400;
/** How far the pointer has to go beyond the smallest width to collapse the column, and from the edge to expand it. */
const COLLAPSE_DISTANCE = 80;

interface ResizableColumnProps {
  /** Identifies the column in its panel group. */
  id: string;
  /** The name under which the width is saved. */
  name: ColumnName;
  /** Says what the column contains. */
  label: string;
  isEdgeDisabled: boolean;
  children: ReactNode;
}

/** A column in a panel group, with the edge at which the user resizes, collapses and expands it. */
export function ResizableColumn({
  id,
  name,
  label,
  isEdgeDisabled,
  children,
}: ResizableColumnProps) {
  const panelRef = usePanelRef();
  const isCollapsed = useColumnsStore(
    (state) => state.columns[name].isCollapsed
  );
  const setIsCollapsed = useColumnsStore((state) => state.setIsCollapsed);
  const [initialWidth] = useState(() =>
    getShownWidth(useColumnsStore.getState().columns[name])
  );

  // A button may also collapse it, which the panel has to be told. It starts with the right width.
  useEffect(
    () =>
      useColumnsStore.subscribe((state, previousState) => {
        const column = state.columns[name];
        const panel = panelRef.current;
        const hasChanged =
          column.isCollapsed !== previousState.columns[name].isCollapsed;

        if (hasChanged && panel?.isCollapsed() !== column.isCollapsed) {
          panel?.resize(getShownWidth(column));
        }
      }),
    [panelRef, name]
  );

  return (
    <>
      <ResizablePanel
        id={id}
        panelRef={panelRef}
        collapsible
        collapsedThreshold={COLLAPSE_DISTANCE}
        defaultSize={initialWidth}
        minSize={MIN_WIDTH}
        maxSize={MAX_WIDTH}
        groupResizeBehavior="preserve-pixel-size"
        onResize={({ inPixels }) => setIsCollapsed(name, inPixels === 0)}
      >
        {/* A collapsed column keeps its state, but the keyboard must not reach it. */}
        <div className="h-full" inert={isCollapsed}>
          {children}
        </div>
      </ResizablePanel>
      <ColumnEdge
        label={label}
        isCollapsed={isCollapsed}
        isDisabled={isEdgeDisabled}
        onExpand={() => setIsCollapsed(name, false)}
      />
    </>
  );
}

function getShownWidth({ width, isCollapsed }: Column): number {
  return isCollapsed ? 0 : width;
}
