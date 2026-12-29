import { useState } from "react";
import { cn } from "cn";
import { FolderIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ProjectDocuments } from "@/features/documents/components/project-documents";
import type {
  Project,
  ProjectDocument,
} from "@/integrations/api/projects/requests";

import { TopBar } from "../../../-components/top-bar";

interface ProjectPanelProps {
  project: Project;
  onOpenDocument: (document: ProjectDocument) => void;
  onDocumentDeleted: (document: ProjectDocument) => void;
}

/**
 * The column with the name of a project and its documents.
 * On narrow screens it lies above the workspace, and a button shows and hides the documents.
 */
export function ProjectPanel({
  project,
  onOpenDocument,
  onDocumentDeleted,
}: ProjectPanelProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  const handleOpenDocument = (document: ProjectDocument) => {
    setIsExpanded(false);
    onOpenDocument(document);
  };

  return (
    <aside
      aria-label="Project"
      className="flex shrink-0 flex-col md:w-64 md:border-r"
    >
      <TopBar
        title={project.name}
        actions={
          <Button
            size="sm"
            variant="outline"
            className="md:hidden"
            aria-expanded={isExpanded}
            onClick={() => setIsExpanded(!isExpanded)}
          >
            <FolderIcon data-icon="inline-start" />
            Documents
          </Button>
        }
      />
      <div
        className={cn(
          "min-h-0 flex-1 max-md:h-[50svh] max-md:flex-none max-md:border-b",
          !isExpanded && "max-md:hidden"
        )}
      >
        <ProjectDocuments
          projectId={project.id}
          onOpen={handleOpenDocument}
          onDeleted={onDocumentDeleted}
        />
      </div>
    </aside>
  );
}
