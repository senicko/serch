import { create } from "zustand";
import { persist } from "zustand/middleware";

interface CollapsedProjectsState {
  projectIds: string[];
  /** Shows the chats of a project in the sidebar. */
  expandProject(projectId: string): void;
  /** Hides the chats of a project in the sidebar. */
  collapseProject(projectId: string): void;
}

/** The projects whose chats are hidden in the sidebar, remembered by the browser. */
export const useCollapsedProjectsStore = create<CollapsedProjectsState>()(
  persist(
    (set) => ({
      projectIds: [],
      expandProject: (projectId) =>
        set((state) => ({
          projectIds: state.projectIds.filter((id) => id !== projectId),
        })),
      collapseProject: (projectId) =>
        set((state) => ({
          projectIds: [
            ...state.projectIds.filter((id) => id !== projectId),
            projectId,
          ],
        })),
    }),
    { name: "collapsed-projects" }
  )
);
