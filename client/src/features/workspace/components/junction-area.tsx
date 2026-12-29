import {
  useState,
  type CSSProperties,
  type PointerEvent,
  type ReactNode,
} from "react";
import { cn } from "cn";

interface Point {
  x: number;
  y: number;
}

/** How far the pointer may be from a line to drag it, in pixels. The workspace library uses the same distance. */
const DRAG_DISTANCE = 5;

interface JunctionAreaProps {
  /** The workspace, which fills the available space. */
  children: ReactNode;
}

/** Shows a dot where lines between panes meet, from which all of these lines can be dragged at once. */
export function JunctionArea({ children }: JunctionAreaProps) {
  const [junction, setJunction] = useState<Point>();

  const handlePointerMove = (event: PointerEvent<HTMLDivElement>) => {
    // A pressed button means that a line or a tab is being dragged.
    const nextJunction =
      event.buttons === 0
        ? findJunction(event.currentTarget, event)
        : undefined;

    if (nextJunction?.x !== junction?.x || nextJunction?.y !== junction?.y) {
      setJunction(nextJunction);
    }
  };

  return (
    <div
      className={cn(
        "relative h-full",
        // The library ignores lines below the pressed element, unless they are inside of it. A real
        // element for the dot would cover them, but a pseudo-element counts as this one.
        junction &&
          "after:absolute after:top-(--junction-y) after:left-(--junction-x) after:size-3 after:-translate-1/2 after:cursor-move after:rounded-xs after:bg-ring"
      )}
      style={
        junction &&
        ({
          "--junction-x": `${junction.x}px`,
          "--junction-y": `${junction.y}px`,
        } as CSSProperties)
      }
      onPointerMove={handlePointerMove}
    >
      {children}
    </div>
  );
}

/** Finds the point near the pointer where lines meet, relative to the element that contains them. */
function findJunction(
  container: HTMLElement,
  { clientX, clientY }: PointerEvent
): Point | undefined {
  const lines = [
    ...container.querySelectorAll("[data-slot=resizable-handle]"),
  ].filter((line) => {
    const { left, top, right, bottom } = line.getBoundingClientRect();

    return (
      clientX >= left - DRAG_DISTANCE &&
      clientX <= right + DRAG_DISTANCE &&
      clientY >= top - DRAG_DISTANCE &&
      clientY <= bottom + DRAG_DISTANCE
    );
  });
  const vertical = lines.find((line) => line.ariaOrientation === "vertical");
  const horizontal = lines.find(
    (line) => line.ariaOrientation === "horizontal"
  );

  if (!vertical || !horizontal) {
    return undefined;
  }

  const bounds = container.getBoundingClientRect();

  return {
    x: vertical.getBoundingClientRect().left - bounds.left,
    y: horizontal.getBoundingClientRect().top - bounds.top,
  };
}
