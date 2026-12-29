import { useQuery } from "@tanstack/react-query";

import {
  SidebarGroup,
  SidebarMenu,
  SidebarMenuItem,
  SidebarMenuSkeleton,
} from "@/components/ui/sidebar";
import type { Chat } from "@/integrations/api/chats/requests";
import { projectsQueryOptions } from "@/integrations/api/projects/queries";

import { ProjectSidebarGroup } from "./project-sidebar-group";
import { SidebarLoadError } from "./sidebar-load-error";

interface ProjectGroupsProps {
  openProjectId: string | undefined;
  /** The chats that are on the screen. */
  visibleChatIds: string[];
  onNewChat: (projectId: string) => void;
  onChatDeleted: (chat: Chat) => void;
}

/** Every project of the user with its chats, newest first. */
export function ProjectGroups({
  openProjectId,
  visibleChatIds,
  onNewChat,
  onChatDeleted,
}: ProjectGroupsProps) {
  const { data: projects, error, refetch } = useQuery(projectsQueryOptions());

  if (projects) {
    return projects.map((project) => (
      <ProjectSidebarGroup
        key={project.id}
        project={project}
        isOpen={project.id === openProjectId}
        visibleChatIds={visibleChatIds}
        onNewChat={() => onNewChat(project.id)}
        onChatDeleted={onChatDeleted}
      />
    ));
  }

  return (
    <SidebarGroup>
      {error ? (
        <SidebarLoadError message={error.message} onRetry={() => refetch()} />
      ) : (
        <SidebarMenu aria-label="Loading projects">
          {["first", "second", "third"].map((key) => (
            <SidebarMenuItem key={key}>
              <SidebarMenuSkeleton />
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      )}
    </SidebarGroup>
  );
}
