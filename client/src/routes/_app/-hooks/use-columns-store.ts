import { create } from "zustand";
import { persist } from "zustand/middleware";

export type ColumnName = "projects" | "project";

export interface Column {
  /** The last width in pixels that was not collapsed. */
  width: number;
  isCollapsed: boolean;
}

interface ColumnsState {
  columns: Record<ColumnName, Column>;
  saveWidth(name: ColumnName, width: number): void;
  setIsCollapsed(name: ColumnName, isCollapsed: boolean): void;
}

const DEFAULT_COLUMN: Column = { width: 256, isCollapsed: false };

/** The columns beside the content of a page, remembered by the browser. */
export const useColumnsStore = create<ColumnsState>()(
  persist(
    (set, get) => {
      const updateColumn = (name: ColumnName, changes: Partial<Column>) =>
        set(({ columns }) => ({
          columns: { ...columns, [name]: { ...columns[name], ...changes } },
        }));

      return {
        columns: { projects: DEFAULT_COLUMN, project: DEFAULT_COLUMN },
        saveWidth: (name, width) => updateColumn(name, { width }),
        setIsCollapsed: (name, isCollapsed) => {
          // This is called for each step of a drag, and each change is written to the browser.
          if (get().columns[name].isCollapsed !== isCollapsed) {
            updateColumn(name, { isCollapsed });
          }
        },
      };
    },
    { name: "columns" }
  )
);
