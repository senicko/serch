import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronRightIcon, PlusIcon } from "lucide-react";

import { DeleteDialog } from "@/components/delete-dialog";
import { RenameDialog } from "@/components/rename-dialog";
import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { SidebarGroup, SidebarGroupLabel } from "@/components/ui/sidebar";
import { Spinner } from "@/components/ui/spinner";
import { MAX_PROJECT_NAME_LENGTH, type Project } from "@/features/projects/api";

import { useCreateChatMutation } from "../-hooks/use-create-chat-mutation";
import { useDeleteProjectMutation } from "../-hooks/use-delete-project-mutation";
import { useRenameProjectMutation } from "../-hooks/use-rename-project-mutation";
import { useCollapsedProjectsStore } from "../-store/use-collapsed-projects-store";
import { ProjectChats } from "./project-chats";
import { RenameDeleteMenu } from "./rename-delete-menu";

const SHOW_ON_HOVER =
  "group-focus-within/project:opacity-100 group-hover/project:opacity-100 aria-expanded:opacity-100 md:opacity-0 pointer-coarse:opacity-100";

interface ProjectSidebarGroupProps {
  project: Project;
  openChatId: string | undefined;
}

/** A project in the sidebar: a link to it, its actions and its chats, which can be hidden. */
export function ProjectSidebarGroup({
  project,
  openChatId,
}: ProjectSidebarGroupProps) {
  const [isRenaming, setIsRenaming] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const isCollapsed = useCollapsedProjectsStore((state) =>
    state.projectIds.includes(project.id)
  );
  const expandProject = useCollapsedProjectsStore(
    (state) => state.expandProject
  );
  const collapseProject = useCollapsedProjectsStore(
    (state) => state.collapseProject
  );
  const createChatMutation = useCreateChatMutation();
  const renameProjectMutation = useRenameProjectMutation(project.id);
  const deleteProjectMutation = useDeleteProjectMutation(project.id);

  const handleExpandedChange = (isExpanded: boolean) => {
    if (isExpanded) {
      expandProject(project.id);
    } else {
      collapseProject(project.id);
    }
  };

  return (
    <SidebarGroup>
      <Collapsible open={!isCollapsed} onOpenChange={handleExpandedChange}>
        <div className="group/project flex items-center">
          <SidebarGroupLabel
            className="min-w-0 shrink hover:text-sidebar-foreground data-[status=active]:bg-sidebar-border data-[status=active]:text-sidebar-foreground"
            render={
              <Link
                to="/projects/$projectId"
                params={{ projectId: project.id }}
              />
            }
          >
            <span className="truncate" title={project.name}>
              {project.name}
            </span>
          </SidebarGroupLabel>
          <CollapsibleTrigger
            render={
              <Button
                variant="ghost"
                size="icon-xs"
                className="mr-auto text-muted-foreground aria-expanded:bg-transparent"
              />
            }
            aria-label={`Chats in ${project.name}`}
          >
            <ChevronRightIcon className="transition-transform in-aria-expanded:rotate-90" />
          </CollapsibleTrigger>
          <Button
            variant="ghost"
            size="icon-xs"
            className={SHOW_ON_HOVER}
            aria-label={`New chat in ${project.name}`}
            disabled={createChatMutation.isPending}
            onClick={() => createChatMutation.mutate(project.id)}
          >
            {createChatMutation.isPending ? <Spinner /> : <PlusIcon />}
          </Button>
          <RenameDeleteMenu
            trigger={
              <Button
                variant="ghost"
                size="icon-xs"
                className={SHOW_ON_HOVER}
              />
            }
            label={`Actions for the project ${project.name}`}
            onRename={() => setIsRenaming(true)}
            onDelete={() => setIsDeleting(true)}
          />
        </div>
        {createChatMutation.error && (
          <p role="alert" className="px-2 py-1 text-xs text-destructive">
            {createChatMutation.error.message}
          </p>
        )}
        <CollapsibleContent>
          <ProjectChats projectId={project.id} openChatId={openChatId} />
        </CollapsibleContent>
      </Collapsible>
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
    </SidebarGroup>
  );
}
