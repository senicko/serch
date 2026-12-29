import { useState, type MouseEvent } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronRightIcon, PlusIcon } from "lucide-react";

import { DeleteDialog } from "@/components/delete-dialog";
import { RenameDeleteMenu } from "@/components/rename-delete-menu";
import { RenameDialog } from "@/components/rename-dialog";
import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { SidebarGroup, SidebarGroupLabel } from "@/components/ui/sidebar";
import { Spinner } from "@/components/ui/spinner";
import type { Chat } from "@/integrations/api/chats/requests";
import {
  MAX_PROJECT_NAME_LENGTH,
  type Project,
} from "@/integrations/api/projects/requests";

import { useCreateChatMutation } from "../hooks/use-create-chat-mutation";
import { useDeleteProjectMutation } from "../hooks/use-delete-project-mutation";
import { useRenameProjectMutation } from "../hooks/use-rename-project-mutation";
import { useCollapsedProjectsStore } from "../store/use-collapsed-projects-store";
import { ProjectChats } from "./project-chats";

const PROJECT_ACTION_CLASS_NAME =
  "z-1 hover:bg-border data-popup-open:bg-border group-focus-within/project:opacity-100 group-hover/project:opacity-100 aria-expanded:opacity-100 md:opacity-0 pointer-coarse:opacity-100";

interface ProjectSidebarGroupProps {
  project: Project;
  /** Whether the page shows this project. */
  isOpen: boolean;
  /** The chats that are on the screen. */
  visibleChatIds: string[];
  onChatDeleted: (chat: Chat) => void;
}

/**
 * A project in the sidebar with a collapsible list of its chats.
 * Clicking its row opens the project, or expands and collapses the list if it is open already.
 */
export function ProjectSidebarGroup({
  project,
  isOpen,
  visibleChatIds,
  onChatDeleted,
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

  const handleClick = (event: MouseEvent) => {
    // The browser opens a new tab or window then.
    if (event.metaKey || event.ctrlKey || event.shiftKey) {
      return;
    }

    if (isOpen) {
      event.preventDefault();
      handleExpandedChange(isCollapsed);
    } else {
      expandProject(project.id);
    }
  };

  return (
    <SidebarGroup>
      <Collapsible open={!isCollapsed} onOpenChange={handleExpandedChange}>
        <div
          data-active={isOpen || undefined}
          className="group/project relative flex items-center rounded-md pr-1 hover:bg-sidebar-accent has-data-popup-open:bg-sidebar-accent data-active:bg-selected data-active:hover:bg-selected"
        >
          <CollapsibleTrigger
            render={
              <Button
                variant="ghost"
                size="icon-xs"
                className="z-1 text-muted-foreground hover:bg-transparent aria-expanded:bg-transparent aria-expanded:text-muted-foreground aria-expanded:hover:text-foreground"
                aria-label={`Chats in ${project.name}`}
              />
            }
          >
            <ChevronRightIcon className="transition-transform in-aria-expanded:rotate-90" />
          </CollapsibleTrigger>
          <SidebarGroupLabel
            // The link covers the whole row, below the buttons.
            className="min-w-0 flex-1 px-1 group-hover/project:text-sidebar-foreground group-data-active/project:text-sidebar-foreground after:absolute after:inset-0 after:rounded-md"
            render={
              <Link
                to="/projects/$projectId"
                params={{ projectId: project.id }}
                onClick={handleClick}
              />
            }
          >
            <span className="truncate" title={project.name}>
              {project.name}
            </span>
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
          />
        </div>
        {createChatMutation.error && (
          <p role="alert" className="px-2 py-1 text-xs text-destructive">
            {createChatMutation.error.message}
          </p>
        )}
        <CollapsibleContent className="pt-1">
          <ProjectChats
            projectId={project.id}
            isProjectOpen={isOpen}
            visibleChatIds={visibleChatIds}
            onChatDeleted={onChatDeleted}
          />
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
