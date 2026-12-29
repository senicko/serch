import { useEffect, type ReactNode } from "react";
import {
  SeparatorOverlay,
  TabCloseButton,
  useWorkspaceRef,
  Workspace as ResizableWorkspace,
  type TabNode,
  type TabRenderProps,
  type WorkspaceClassNames,
  type WorkspaceImperativeHandle,
  type WorkspaceStyles,
} from "react-resizable-panels";
import { cn } from "cn";
import {
  FileTextIcon,
  MessageSquareIcon,
  MessageSquarePlusIcon,
  MoveIcon,
  XIcon,
  type LucideIcon,
} from "lucide-react";

import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyTitle,
} from "@/components/ui/empty";
import { ResizableHandle } from "@/components/ui/resizable";

import { usePreventHeaderTextSelection } from "../hooks/use-prevent-header-text-selection";
import { useWorkspaceLayout } from "../hooks/use-workspace-layout";
import {
  useWorkspaceStore,
  type TabChange,
} from "../store/use-workspace-store";
import {
  chooseTabPlace,
  findTabPlace,
  getTabId,
  type TabContent,
  type TabPlace,
} from "../tabs";
import { JunctionArea } from "./junction-area";
import { OpenTabWindow } from "./open-tab-window";

const TAB_ICONS: Record<TabContent["kind"], LucideIcon> = {
  chat: MessageSquareIcon,
  "new-chat": MessageSquarePlusIcon,
  document: FileTextIcon,
};

const CLASS_NAMES: WorkspaceClassNames<TabContent> = {
  // The tab bar is as high as the top bar of a page, so that their lines meet.
  // The library puts what it shows during a drag only just above the panes, so their layers stay inside.
  tabset:
    "isolate flex h-full flex-col bg-background [--top-inset:--spacing(12.25)]",
  header: "relative z-10 flex h-(--top-inset) shrink-0",
  // The open tab paints the bar, so the list does it only without tabs.
  tabList:
    "isolate flex min-w-0 flex-1 items-end -space-x-1.5 overflow-x-auto no-scrollbar empty:border-b empty:bg-secondary",
  // The bends of the open tab lie in the padding, so that they are scrolled into view with the tab.
  tab: "group/tab relative flex h-11 max-w-59 shrink-0 cursor-grab items-center gap-1.5 pr-3 pb-1 pl-3.5 text-sm text-muted-foreground outline-none select-none before:absolute before:inset-x-1.5 before:top-0.5 before:bottom-1.5 before:-z-10 before:rounded-md not-data-tab-selected:hover:before:bg-background/60 focus-visible:before:ring-2 focus-visible:before:ring-ring focus-visible:before:ring-inset data-tab-selected:text-foreground",
  tabPanels: "min-h-0 flex-1",
  // A new chat does not scroll behind the bar.
  tabContent: ({ data: { kind } }) =>
    cn("h-full", kind !== "new-chat" && "open-tab-content"),
  dropIndicator:
    "rounded-md border border-ring bg-ring/20 transition-[inset] duration-150",
  dragPreview:
    "flex max-w-56 items-center gap-1.5 rounded-md border bg-popover px-2.5 py-1.5 text-sm text-popover-foreground shadow-md",
};

// The library sets a z-index inline, which a class cannot replace.
const STYLES: WorkspaceStyles<TabContent> = {
  // Above the top bar and the sidebar.
  dragPreview: { zIndex: 50 },
};

interface WorkspaceProps {
  projectId: string;
  /** Returns the title of a tab. */
  renderTitle: (content: TabContent) => ReactNode;
  /** Returns what a tab shows. It has to scroll by itself. */
  renderContent: (content: TabContent) => ReactNode;
}

/** Shows the open tabs of a project in panes that can be resized, split and rearranged. */
export function Workspace(props: WorkspaceProps) {
  const { layoutId } = useWorkspaceLayout(props.projectId);

  return <WorkspacePanes key={layoutId} {...props} />;
}

function WorkspacePanes({
  projectId,
  renderTitle,
  renderContent,
}: WorkspaceProps) {
  const workspaceRef = useWorkspaceRef<TabContent>();
  const { layoutId, layout, isNarrow } = useWorkspaceLayout(projectId);
  const saveLayout = useWorkspaceStore((state) => state.saveLayout);
  const takeChanges = useWorkspaceStore((state) => state.takeChanges);

  usePreventHeaderTextSelection();

  useEffect(() => {
    const applyChanges = () => {
      const workspace = workspaceRef.current;

      if (workspace) {
        for (const change of takeChanges(projectId)) {
          applyTabChange(workspace, change, isNarrow);
        }
      }
    };

    applyChanges();

    return useWorkspaceStore.subscribe(applyChanges);
  }, [workspaceRef, takeChanges, projectId, isNarrow]);

  const renderTab = (tab: TabNode<TabContent>, props: TabRenderProps) => {
    const Icon = TAB_ICONS[tab.data.kind];

    return (
      <div {...props}>
        <OpenTabWindow />
        <Icon className="size-3.5 shrink-0 group-hover/tab:hidden" />
        <MoveIcon className="hidden size-3.5 shrink-0 group-hover/tab:block" />
        <span className="truncate">{renderTitle(tab.data)}</span>
        <TabCloseButton
          aria-label="Close tab"
          className="rounded-sm p-0.5 text-muted-foreground opacity-0 group-hover/tab:opacity-100 group-data-tab-selected/tab:opacity-100 hover:bg-border hover:text-foreground focus-visible:opacity-100"
        >
          <XIcon className="size-3.5" />
        </TabCloseButton>
      </div>
    );
  };

  return (
    <JunctionArea>
      <ResizableWorkspace<TabContent>
        workspaceRef={workspaceRef}
        className="h-full"
        defaultModel={layout}
        onModelChanged={(changedLayout) => saveLayout(layoutId, changedLayout)}
        classNames={CLASS_NAMES}
        styles={STYLES}
        tabsetMinWidth="200px"
        tabsetMinHeight="120px"
        tabRemovalSelectionBehavior="recent"
        // Drawing a chat and a PDF in every size on the way is too slow in Safari.
        resizePreviewMode="separator"
        // A hidden chat closes its connection to a run, because browsers allow only a few at once.
        hiddenTabBehavior={({ data }) =>
          data.kind === "chat" ? "activity" : "keep-mounted"
        }
        renderTab={renderTab}
        renderDragPreview={({ data }) => (
          <span className="truncate">{renderTitle(data)}</span>
        )}
        renderSeparator={(orientation) => (
          <ResizableHandle
            // The ends of lines overlap where they meet, so that dragging this point moves all of them.
            className={orientation === "horizontal" ? "-my-2" : "-mx-2 w-auto!"}
            preview={
              <SeparatorOverlay
                className={cn(
                  "bg-ring",
                  orientation === "horizontal"
                    ? "w-0.75 -translate-x-px"
                    : "h-0.75 -translate-y-px"
                )}
              />
            }
          />
        )}
        renderTabContent={({ data }) => renderContent(data)}
        renderEmptyTabset={() => (
          <Empty className="h-full">
            <EmptyHeader>
              <EmptyTitle>Nothing is open</EmptyTitle>
              <EmptyDescription>
                Open a chat or a document of this project.
              </EmptyDescription>
            </EmptyHeader>
          </Empty>
        )}
      />
    </JunctionArea>
  );
}

function applyTabChange(
  workspace: WorkspaceImperativeHandle<TabContent>,
  change: TabChange,
  isNarrow: boolean
) {
  const id = getTabId(change.content);

  switch (change.action) {
    case "open":
      openTab(workspace, change.content, isNarrow);
      break;
    case "close":
      workspace.closeTab(id);
      break;
    case "replace":
      openTab(
        workspace,
        change.replacement,
        isNarrow,
        findTabPlace(workspace.getModel(), id)
      );
      // Closing it first could remove its pane.
      workspace.closeTab(id);
  }
}

/**
 * Opens a tab, or selects it if it is open.
 *
 * @param place Where a new tab goes, chosen by its kind if left out.
 */
function openTab(
  workspace: WorkspaceImperativeHandle<TabContent>,
  content: TabContent,
  isNarrow: boolean,
  place?: TabPlace
) {
  const id = getTabId(content);
  const defaultPlace = isNarrow
    ? {}
    : chooseTabPlace(
        workspace.getModel(),
        content,
        workspace.getActiveTabsetId()
      );

  // This only selects the tab if it is open.
  workspace.addTab(
    { id, data: content, disableDrag: isNarrow },
    place ?? defaultPlace
  );

  if (content.kind === "document" && content.citation) {
    workspace.updateTab(id, { data: content });
  }
}
