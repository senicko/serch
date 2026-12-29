import { useQuery } from "@tanstack/react-query";

import {
  ListSection,
  ListSectionAction,
  ListSectionEmpty,
  ListSectionError,
  ListSectionSkeleton,
} from "@/components/list-section";
import { SidebarMenu } from "@/components/ui/sidebar";
import { projectsQueryOptions } from "@/integrations/api/projects/queries";

import { CreateProjectDialog } from "./create-project-dialog";
import { ProjectItem } from "./project-item";

interface ProjectListProps {
  openProjectId: string | undefined;
}

/** Every project of the user, newest first, with a button for creating one. */
export function ProjectList({ openProjectId }: ProjectListProps) {
  const { data: projects, error, refetch } = useQuery(projectsQueryOptions());

  return (
    <ListSection
      title="Projects"
      action={
        <CreateProjectDialog
          trigger={<ListSectionAction label="New project" />}
        />
      }
    >
      {projects?.length === 0 && (
        <ListSectionEmpty>No projects yet</ListSectionEmpty>
      )}
      {projects && projects.length > 0 && (
        <SidebarMenu className="gap-1">
          {projects.map((project) => (
            <ProjectItem
              key={project.id}
              project={project}
              isOpen={project.id === openProjectId}
            />
          ))}
        </SidebarMenu>
      )}
      {!projects && !error && <ListSectionSkeleton label="Loading projects" />}
      {!projects && error && (
        <ListSectionError
          message={error.message}
          onRetry={() => void refetch()}
        />
      )}
    </ListSection>
  );
}
