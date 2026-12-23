import { Link } from "@tanstack/react-router";

import { EmptyList } from "@/components/empty-list";
import { Item, ItemContent, ItemGroup, ItemTitle } from "@/components/ui/item";
import type { Project } from "@/features/projects/api";

interface ProjectListProps {
  projects: Project[];
}

export function ProjectList({ projects }: ProjectListProps) {
  if (projects.length === 0) {
    return (
      <EmptyList
        title="No projects yet"
        description="Create one to get started."
      />
    );
  }

  return (
    <ItemGroup>
      {projects.map((project) => (
        <div role="listitem" key={project.id}>
          <Item
            variant="outline"
            render={
              <Link
                to="/projects/$projectId"
                params={{ projectId: project.id }}
              />
            }
          >
            <ItemContent>
              <ItemTitle>{project.name}</ItemTitle>
            </ItemContent>
          </Item>
        </div>
      ))}
    </ItemGroup>
  );
}
