import { Link, useLocation } from "@tanstack/react-router";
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

  useCloseSidebarOnNavigation();

  return (
    <Sidebar>
      <AppSidebarHeader user={user} />
      <SidebarGroup>
        <SidebarMenu className="gap-1">
          <SidebarMenuItem>
            <SidebarMenuButton
              isActive={isStartPageOpen}
              className="data-active:bg-selected data-active:hover:bg-selected"
              render={<Link to="/" />}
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
          <ProjectGroups />
        </nav>
      </SidebarContent>
    </Sidebar>
  );
}
