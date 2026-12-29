import { useState } from "react";
import { Link } from "@tanstack/react-router";

import { DeleteDialog } from "@/components/delete-dialog";
import { RenameDialog } from "@/components/rename-dialog";
import { SidebarMenuItem } from "@/components/ui/sidebar";
import {
  MAX_PROJECT_NAME_LENGTH,
  type Project,
} from "@/integrations/api/projects/requests";

import { useDeleteProjectMutation } from "../hooks/use-delete-project-mutation";
import { useRenameProjectMutation } from "../hooks/use-rename-project-mutation";
import { ItemLink } from "./item-link";
import { ItemMenu } from "./item-menu";

interface ProjectItemProps {
  project: Project;
  /** Whether the page shows this project. */
  isOpen: boolean;
}

/** A link to a project, with a menu for renaming and deleting it. */
export function ProjectItem({ project, isOpen }: ProjectItemProps) {
  const [isRenaming, setIsRenaming] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const renameProjectMutation = useRenameProjectMutation(project.id);
  const deleteProjectMutation = useDeleteProjectMutation(project.id);

  return (
    <SidebarMenuItem>
      <ItemLink
        isActive={isOpen}
        render={
          <Link to="/projects/$projectId" params={{ projectId: project.id }} />
        }
      >
        {project.name}
      </ItemLink>
      <ItemMenu
        label={`Actions for the project ${project.name}`}
        onRename={() => setIsRenaming(true)}
        onDelete={() => setIsDeleting(true)}
      />
      <RenameDialog
        title="Rename project"
        label="Name"
        currentName={project.name}
        maxLength={MAX_PROJECT_NAME_LENGTH}
        mutation={renameProjectMutation}
        isOpen={isRenaming}
        onOpenChange={setIsRenaming}
      />
      <DeleteDialog
        title="Delete this project?"
        description="Its chats are deleted too. This cannot be undone."
        mutation={deleteProjectMutation}
        isOpen={isDeleting}
        onOpenChange={setIsDeleting}
      />
    </SidebarMenuItem>
  );
}
