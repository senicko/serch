import { useSyncExternalStore } from "react";

import { useWorkspaceStore } from "../store/use-workspace-store";
import { DEFAULT_LAYOUT, mergePanes, type Layout } from "../tabs";

interface WorkspaceLayout {
  /** The name under which the layout is saved. */
  layoutId: string;
  layout: Layout;
  /** Whether there is only space for one pane. */
  isNarrow: boolean;
}

/** Returns the layout of a project for the current width. Narrow windows have their own, with one pane. */
export function useWorkspaceLayout(projectId: string): WorkspaceLayout {
  const isNarrow = useSyncExternalStore(subscribeToWidth, isWindowNarrow);
  const layoutId = isNarrow ? `${projectId} narrow` : projectId;
  const savedLayout = useWorkspaceStore(({ layouts }) => layouts[layoutId]);
  const wideLayout = useWorkspaceStore(
    ({ layouts }) => layouts[projectId] ?? DEFAULT_LAYOUT
  );

  return {
    layoutId,
    layout: savedLayout ?? (isNarrow ? mergePanes(wideLayout) : wideLayout),
    isNarrow,
  };
}

/** Matches the width below which the sidebar covers the page. */
const NARROW_QUERY = "(max-width: 767px)";

const isWindowNarrow = () => window.matchMedia(NARROW_QUERY).matches;

function subscribeToWidth(onChange: () => void) {
  const query = window.matchMedia(NARROW_QUERY);

  query.addEventListener("change", onChange);

  return () => query.removeEventListener("change", onChange);
}
