import {
  normalizeWorkspaceModel,
  type TabDropTarget,
  type TabsetNode,
  type WorkspaceModel,
  type WorkspaceNode,
} from "react-resizable-panels";

/** A place in a document that the user has asked to see. */
export interface OpenedCitation {
  chunkId: string;
  /** When it was opened, which tells a repeated click on the same citation apart. */
  openedAt: number;
}

/** What a tab of a workspace shows. */
export type TabContent =
  | { kind: "chat"; chatId: string }
  | { kind: "new-chat" }
  | { kind: "document"; documentId: string; citation?: OpenedCitation };

/** The arrangement of the tabs of a project. */
export type Layout = WorkspaceModel<TabContent>;

/** Where a new tab goes, in the form that the workspace library expects. */
export interface TabPlace {
  tabsetId?: string;
  /** Position among the tabs of the pane, at the end if left out. */
  index?: number;
  target?: TabDropTarget;
}

const TAB_KINDS = new Set<TabContent["kind"]>(["chat", "new-chat", "document"]);

/** The layout of a project that was never opened before. */
export const DEFAULT_LAYOUT: Layout = {
  version: 1,
  root: { type: "tabset", id: "root", tabs: [] },
};

/** Returns a layout that was saved earlier, without tabs of unknown kinds, or null if it is damaged. */
export const readLayout = (value: unknown): Layout | null =>
  normalizeWorkspaceModel<TabContent>(value, {
    // The list of documents used to be a tab.
    mapTab: (tab) => (TAB_KINDS.has(tab.data.kind) ? tab : null),
  });

/** Returns the ID of the only tab that may show this content. */
export function getTabId(content: TabContent): string {
  switch (content.kind) {
    case "chat":
      return `chat:${content.chatId}`;
    case "document":
      return `document:${content.documentId}`;
    case "new-chat":
      return "new-chat";
  }
}

/**
 * Chooses where a new tab opens. It joins tabs of its kind if there are any. Otherwise it gets its
 * own pane, with chats to the left of PDFs. Both then share the space that one of them had, so that
 * the other panes keep their sizes.
 *
 * @param activeTabsetId The pane that the user worked in last, preferred if several would do.
 */
export function chooseTabPlace(
  layout: Layout,
  { kind }: TabContent,
  activeTabsetId: string | undefined
): TabPlace {
  const tabsets = listTabsets(layout.root).toSorted(
    (a, b) => Number(b.id === activeTabsetId) - Number(a.id === activeTabsetId)
  );
  const isDocument = kind === "document";
  const tabsetOfKind = tabsets.find(({ tabs }) =>
    tabs.some(({ data }) => (data.kind === "document") === isDocument)
  );

  if (tabsetOfKind) {
    return { tabsetId: tabsetOfKind.id };
  }

  const [neighbor] = tabsets;

  return neighbor.tabs.length === 0
    ? { tabsetId: neighbor.id }
    : {
        target: {
          region: isDocument ? "right" : "left",
          tabsetId: neighbor.id,
        },
      };
}

/** Returns the place of an open tab, or undefined if it is not open. */
export function findTabPlace(
  layout: Layout,
  tabId: string
): TabPlace | undefined {
  for (const { id, tabs } of listTabsets(layout.root)) {
    const index = tabs.findIndex((tab) => tab.id === tabId);

    if (index !== -1) {
      return { tabsetId: id, index };
    }
  }

  return undefined;
}

/** Lists the chats that are on the screen. */
export function listVisibleChatIds(layout: Layout): string[] {
  return listTabsets(layout.root).flatMap(({ tabs, selectedId }) =>
    tabs.flatMap(({ id, data }) =>
      id === selectedId && data.kind === "chat" ? [data.chatId] : []
    )
  );
}

/** Puts all tabs into one pane that cannot be split, for windows without space for several. */
export function mergePanes(layout: Layout): Layout {
  const tabsets = listTabsets(layout.root);

  return {
    version: 1,
    root: {
      type: "tabset",
      id: "root",
      tabs: tabsets.flatMap(({ tabs }) =>
        tabs.map(({ id, data }) => ({ id, data, disableDrag: true }))
      ),
      selectedId: tabsets[0].selectedId,
    },
  };
}

function listTabsets(
  node: WorkspaceNode<TabContent>
): TabsetNode<TabContent>[] {
  return node.type === "tabset" ? [node] : node.children.flatMap(listTabsets);
}
