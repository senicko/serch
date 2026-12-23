import { useQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";

import {
  SidebarGroup,
  SidebarMenu,
  SidebarMenuItem,
  SidebarMenuSkeleton,
} from "@/components/ui/sidebar";
import { projectsQueryOptions } from "@/integrations/api/projects/queries";

import { ProjectSidebarGroup } from "./project-sidebar-group";
import { SidebarLoadError } from "./sidebar-load-error";

/** Every project of the user with its chats, newest first. */
export function ProjectGroups() {
  const { data: projects, error, refetch } = useQuery(projectsQueryOptions());
  const { projectId: openProjectId, chatId: openChatId } = useParams({
    strict: false,
  });

  if (projects) {
    return projects.map((project) => (
      <ProjectSidebarGroup
        key={project.id}
        project={project}
        isOpen={project.id === openProjectId}
        openChatId={openChatId}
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
