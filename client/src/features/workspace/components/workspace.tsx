import { useEffect, type ReactNode } from "react";
import {
  TabCloseButton,
  useWorkspaceRef,
  Workspace as ResizableWorkspace,
  type TabNode,
  type TabRenderProps,
  type WorkspaceClassNames,
  type WorkspaceImperativeHandle,
} from "react-resizable-panels";
import {
  FileTextIcon,
  FolderIcon,
  MessageSquareIcon,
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

import { useWorkspaceLayout } from "../hooks/use-workspace-layout";
import {
  useWorkspaceStore,
  type TabChange,
} from "../store/use-workspace-store";
import { chooseTabPlace, getTabId, type TabContent } from "../tabs";
import { JunctionArea } from "./junction-area";

const TAB_ICONS: Record<TabContent["kind"], LucideIcon> = {
  chat: MessageSquareIcon,
  documents: FolderIcon,
  document: FileTextIcon,
};

const CLASS_NAMES: WorkspaceClassNames<TabContent> = {
  tabset: "flex h-full flex-col bg-background",
  header: "flex h-10 shrink-0 items-center border-b px-1.5",
  tabList:
    "flex h-full min-w-0 flex-1 items-center gap-1 overflow-x-auto no-scrollbar",
  tab: "group/tab flex h-7 max-w-56 shrink-0 cursor-grab items-center gap-1.5 rounded-md pr-1 pl-2 text-sm text-muted-foreground outline-none select-none hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring data-tab-selected:bg-selected data-tab-selected:text-foreground",
  tabPanels: "min-h-0 flex-1",
  tabContent: "h-full",
  dropIndicator:
    "rounded-md border border-ring bg-ring/20 transition-[inset] duration-150",
  dragPreview:
    "flex max-w-56 items-center gap-1.5 rounded-md border bg-popover px-2.5 py-1.5 text-sm text-popover-foreground shadow-md",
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
        tabsetMinWidth="200px"
        tabsetMinHeight="120px"
        tabRemovalSelectionBehavior="recent"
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
          />
        )}
        renderTabContent={({ data }) => renderContent(data)}
        renderEmptyTabset={() => (
          <Empty className="h-full">
            <EmptyHeader>
              <EmptyTitle>Nothing is open</EmptyTitle>
              <EmptyDescription>
                Open a chat from the sidebar, or the documents of this project.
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
  { action, content }: TabChange,
  isNarrow: boolean
) {
  const id = getTabId(content);

  if (action === "close") {
    workspace.closeTab(id);
    return;
  }

  // This only selects the tab if it is open.
  workspace.addTab(
    { id, data: content, disableDrag: isNarrow },
    isNarrow
      ? {}
      : chooseTabPlace(
          workspace.getModel(),
          content,
          workspace.getActiveTabsetId()
        )
  );

  if (content.kind === "document" && content.citation) {
    workspace.updateTab(id, { data: content });
  }
}
