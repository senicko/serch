import { create } from "zustand";
import { persist } from "zustand/middleware";

import { readLayout, type Layout, type TabContent } from "../tabs";

/** A tab that a workspace has to open, close or replace. */
export type TabChange = {
  projectId: string;
  content: TabContent;
} & (
  | { action: "open" | "close" }
  | { action: "replace"; replacement: TabContent }
);

interface WorkspaceState {
  /** The last layouts, by the ID from `useWorkspaceLayout`. */
  layouts: Record<string, Layout>;
  /** Changes that wait until the workspace of their project is on the screen. */
  pendingChanges: TabChange[];
  saveLayout(layoutId: string, layout: Layout): void;
  /** Opens a tab in the workspace of a project, or selects it if it is open. */
  openTab(projectId: string, content: TabContent): void;
  /** Closes a tab in the workspace of a project if it is open. */
  closeTab(projectId: string, content: TabContent): void;
  /** Puts another tab in the place of an open one, or only opens it if there is none. */
  replaceTab(
    projectId: string,
    content: TabContent,
    replacement: TabContent
  ): void;
  /** Returns the pending changes of a project, oldest first, and removes them. */
  takeChanges(projectId: string): TabChange[];
}

/** The arrangement of tabs in each project, remembered by the browser. */
export const useWorkspaceStore = create<WorkspaceState>()(
  persist(
    (set, get) => {
      const addChange = (change: TabChange) =>
        set(({ pendingChanges }) => ({
          pendingChanges: [...pendingChanges, change],
        }));

      return {
        layouts: {},
        pendingChanges: [],
        saveLayout: (layoutId, layout) =>
          set(({ layouts }) => ({
            layouts: { ...layouts, [layoutId]: layout },
          })),
        openTab: (projectId, content) =>
          addChange({ projectId, action: "open", content }),
        closeTab: (projectId, content) =>
          addChange({ projectId, action: "close", content }),
        replaceTab: (projectId, content, replacement) =>
          addChange({ projectId, action: "replace", content, replacement }),
        takeChanges: (projectId) => {
          const { pendingChanges } = get();
          const isTaken = (change: TabChange) => change.projectId === projectId;
          const takenChanges = pendingChanges.filter(isTaken);

          // Setting the state would call the subscriber that asks for changes again.
          if (takenChanges.length > 0) {
            set({
              pendingChanges: pendingChanges.filter(
                (change) => !isTaken(change)
              ),
            });
          }

          return takenChanges;
        },
      };
    },
    {
      name: "workspaces",
      partialize: ({ layouts }) => ({ layouts }),
      merge: (saved, state) => ({ ...state, layouts: readLayouts(saved) }),
    }
  )
);

/** Returns the layouts that the browser remembered, without those that are damaged. */
function readLayouts(saved: unknown): Record<string, Layout> {
  const { layouts } = (saved ?? {}) as { layouts?: Record<string, unknown> };

  return Object.fromEntries(
    Object.entries(layouts ?? {}).flatMap(([layoutId, value]) => {
      const layout = readLayout(value);

      return layout ? [[layoutId, layout]] : [];
    })
  );
}
