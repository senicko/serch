import {
  Link,
  useLocation,
  useNavigate,
  useParams,
} from "@tanstack/react-router";
import { FolderPlusIcon, PlusIcon } from "lucide-react";

import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar";
import { CreateProjectDialog } from "@/features/projects/components/create-project-dialog";
import { ProjectGroups } from "@/features/projects/components/project-groups";
import { useWorkspaceLayout } from "@/features/workspace/hooks/use-workspace-layout";
import { useWorkspaceStore } from "@/features/workspace/store/use-workspace-store";
import { listVisibleChatIds } from "@/features/workspace/tabs";
import type { User } from "@/integrations/api/auth/requests";

import { useCloseSidebarOnNavigation } from "../-hooks/use-close-sidebar-on-navigation";
import { AppSidebarHeader } from "./app-sidebar-header";

interface AppSidebarProps {
  user: User;
}

/** The main navigation of the app, with every project and its chats. */
export function AppSidebar({ user }: AppSidebarProps) {
  const isStartPageOpen = useLocation({
    select: ({ pathname }) => pathname === "/",
  });

  const { projectId } = useParams({ strict: false });
  const { layout } = useWorkspaceLayout(projectId ?? "");
  const openTab = useWorkspaceStore((state) => state.openTab);
  const closeTab = useWorkspaceStore((state) => state.closeTab);
  const navigate = useNavigate();

  useCloseSidebarOnNavigation();

  const handleNewChat = (newChatProjectId: string) => {
    openTab(newChatProjectId, { kind: "new-chat" });
    void navigate({
      to: "/projects/$projectId",
      params: { projectId: newChatProjectId },
    });
  };

  return (
    <Sidebar>
      <AppSidebarHeader user={user} />
      <SidebarGroup>
        <SidebarMenu className="gap-1">
          <SidebarMenuItem>
            <SidebarMenuButton
              isActive={isStartPageOpen}
              className="data-active:bg-selected data-active:hover:bg-selected"
              render={<Link to="/" search={{ projectId }} />}
            >
              <PlusIcon />
              <span>New chat</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
          <SidebarMenuItem>
            <CreateProjectDialog
              trigger={
                <SidebarMenuButton>
                  <FolderPlusIcon />
                  <span>New project</span>
                </SidebarMenuButton>
              }
            />
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarGroup>
      <SidebarContent>
        <nav aria-label="Projects and chats">
          <ProjectGroups
            openProjectId={projectId}
            visibleChatIds={listVisibleChatIds(layout)}
            onNewChat={handleNewChat}
            onChatDeleted={({ id, project_id }) =>
              closeTab(project_id, { kind: "chat", chatId: id })
            }
          />
        </nav>
      </SidebarContent>
    </Sidebar>
  );
}
