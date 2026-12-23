import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronRightIcon, FolderOpenIcon, PlusIcon } from "lucide-react";

import { DeleteDialog } from "@/components/delete-dialog";
import { RenameDialog } from "@/components/rename-dialog";
import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { DropdownMenuItem } from "@/components/ui/dropdown-menu";
import { SidebarGroup, SidebarGroupLabel } from "@/components/ui/sidebar";
import { Spinner } from "@/components/ui/spinner";
import {
  MAX_PROJECT_NAME_LENGTH,
  type Project,
} from "@/integrations/api/projects/requests";

import { useCreateChatMutation } from "../-hooks/use-create-chat-mutation";
import { useDeleteProjectMutation } from "../-hooks/use-delete-project-mutation";
import { useRenameProjectMutation } from "../-hooks/use-rename-project-mutation";
import { useCollapsedProjectsStore } from "../-store/use-collapsed-projects-store";
import { ProjectChats } from "./project-chats";
import { RenameDeleteMenu } from "./rename-delete-menu";

const PROJECT_ACTION_CLASS_NAME =
  "group-focus-within/project:opacity-100 group-hover/project:opacity-100 aria-expanded:opacity-100 md:opacity-0 pointer-coarse:opacity-100";

interface ProjectSidebarGroupProps {
  project: Project;
  /** Whether the page shows this project. */
  isOpen: boolean;
  openChatId: string | undefined;
}

/** A project in the sidebar with a collapsible list of its chats. */
export function ProjectSidebarGroup({
  project,
  isOpen,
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
        <div
          data-active={isOpen || undefined}
          className="group/project flex items-center rounded-md pr-1 hover:bg-sidebar-accent data-active:bg-sidebar-border data-active:hover:bg-sidebar-border"
        >
          <SidebarGroupLabel
            className="min-w-0 flex-1 gap-2 group-hover/project:text-sidebar-foreground group-data-active/project:text-sidebar-foreground"
            render={<CollapsibleTrigger />}
          >
            <span className="truncate" title={project.name}>
              {project.name}
            </span>
            <ChevronRightIcon className="size-3! transition-transform in-aria-expanded:rotate-90" />
          </SidebarGroupLabel>
          <Button
            variant="ghost"
            size="icon-xs"
            className={PROJECT_ACTION_CLASS_NAME}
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
                className={PROJECT_ACTION_CLASS_NAME}
              />
            }
            label={`Actions for the project ${project.name}`}
            onRename={() => setIsRenaming(true)}
            onDelete={() => setIsDeleting(true)}
          >
            <DropdownMenuItem
              render={
                <Link
                  to="/projects/$projectId"
                  params={{ projectId: project.id }}
                />
              }
            >
              <FolderOpenIcon />
              Open project
            </DropdownMenuItem>
          </RenameDeleteMenu>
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
