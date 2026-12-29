import { ChevronDownIcon, FolderIcon } from "lucide-react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { InputGroupButton } from "@/components/ui/input-group";
import type { Project } from "@/integrations/api/projects/requests";

interface ProjectSelectProps {
  projects: Project[];
  selectedProject: Project;
  onSelect: (projectId: string) => void;
}

/** Shows the project that a new chat belongs to, and lets the user choose another one. */
export function ProjectSelect({
  projects,
  selectedProject,
  onSelect,
}: ProjectSelectProps) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <InputGroupButton
            size="sm"
            className="min-w-0 shrink"
            aria-label={`Project: ${selectedProject.name}`}
          />
        }
      >
        <FolderIcon data-icon="inline-start" />
        <span className="truncate">{selectedProject.name}</span>
        <ChevronDownIcon data-icon="inline-end" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-auto max-w-80 min-w-48">
        <DropdownMenuRadioGroup
          value={selectedProject.id}
          onValueChange={onSelect}
        >
          {projects.map(({ id, name }) => (
            <DropdownMenuRadioItem key={id} value={id} closeOnClick>
              <span className="truncate">{name}</span>
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
