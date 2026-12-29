import {
  normalizeWorkspaceModel,
  type TabDropTarget,
  type TabNode,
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
  | { kind: "documents" }
  | { kind: "document"; documentId: string; citation?: OpenedCitation };

/** The arrangement of the tabs of a project. */
export type Layout = WorkspaceModel<TabContent>;

/** Where a new tab goes, in the form that the workspace library expects. */
interface TabPlace {
  tabsetId?: string;
  target?: TabDropTarget;
  /** Percentage of the space for a new pane. */
  size?: number;
}

const DOCUMENTS_TAB: TabNode<TabContent> = {
  id: "documents",
  data: { kind: "documents" },
};

/** The layout of a project that was never opened before. */
export const DEFAULT_LAYOUT: Layout = {
  version: 1,
  root: { type: "tabset", id: "root", tabs: [DOCUMENTS_TAB] },
};

/** Returns a layout that was saved earlier, or null if it is damaged. */
export const readLayout = (value: unknown): Layout | null =>
  normalizeWorkspaceModel<TabContent>(value);

/** Returns the ID of the only tab that may show this content. */
export function getTabId(content: TabContent): string {
  switch (content.kind) {
    case "chat":
      return `chat:${content.chatId}`;
    case "document":
      return `document:${content.documentId}`;
    case "documents":
      return DOCUMENTS_TAB.id;
  }
}

/**
 * Chooses where a new tab opens. It joins tabs of its kind if there are any. Otherwise it gets its
 * own pane, with chats on the left, PDFs beside them and the list of documents on the right.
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
  const findTabset = (searchedKind: TabContent["kind"]) =>
    tabsets.find(({ tabs }) =>
      tabs.some(({ data }) => data.kind === searchedKind)
    );

  const tabsetOfKind = findTabset(kind);

  if (tabsetOfKind) {
    return { tabsetId: tabsetOfKind.id };
  }

  if (tabsets.every(({ tabs }) => tabs.length === 0)) {
    return { tabsetId: tabsets[0].id };
  }

  if (kind === "documents") {
    return { target: { edge: "right" }, size: 30 };
  }

  const chatTabset = findTabset("chat");

  return kind === "document" && chatTabset
    ? { target: { region: "right", tabsetId: chatTabset.id } }
    : { target: { edge: "left" }, size: 65 };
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
