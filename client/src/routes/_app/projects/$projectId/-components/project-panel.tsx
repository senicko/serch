import { useState } from "react";
import { cn } from "cn";
import { ChevronDownIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ProjectDocuments } from "@/features/documents/components/project-documents";
import { ProjectChats } from "@/features/projects/components/project-chats";
import type { Chat } from "@/integrations/api/chats/requests";
import type {
  Project,
  ProjectDocument,
} from "@/integrations/api/projects/requests";

import { TopBar } from "../../../-components/top-bar";
import { useBeforeNavigation } from "../../../-hooks/use-before-navigation";

interface ProjectPanelProps {
  project: Project;
  /** The chats that are on the screen. */
  visibleChatIds: string[];
  onNewChat: () => void;
  onChatDeleted: (chat: Chat) => void;
  onOpenDocument: (document: ProjectDocument) => void;
  onDocumentDeleted: (document: ProjectDocument) => void;
}

/**
 * The name of a project with its chats and documents. It fills its column.
 * On narrow screens a button shows and hides the lists.
 */
export function ProjectPanel({
  project,
  visibleChatIds,
  onNewChat,
  onChatDeleted,
  onOpenDocument,
  onDocumentDeleted,
}: ProjectPanelProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  useBeforeNavigation(() => setIsExpanded(false));

  const handleNewChat = () => {
    setIsExpanded(false);
    onNewChat();
  };

  const handleOpenDocument = (document: ProjectDocument) => {
    setIsExpanded(false);
    onOpenDocument(document);
  };

  return (
    <aside
      aria-label="Project"
      className="flex h-full flex-col bg-sidebar max-md:h-auto"
    >
      <TopBar
        title={project.name}
        className="bg-sidebar"
        actions={
          <Button
            size="sm"
            variant="outline"
            className="md:hidden"
            aria-expanded={isExpanded}
            onClick={() => setIsExpanded(!isExpanded)}
          >
            Contents
            <ChevronDownIcon
              data-icon="inline-end"
              className="transition-transform in-aria-expanded:rotate-180"
            />
          </Button>
        }
      />
      <div
        className={cn(
          "flex min-h-0 flex-1 flex-col max-md:h-[50svh] max-md:flex-none max-md:border-b",
          !isExpanded && "max-md:hidden"
        )}
      >
        <ProjectChats
          projectId={project.id}
          visibleChatIds={visibleChatIds}
          // Many chats must not push the documents off the screen.
          className="max-h-1/2 shrink-0"
          onNewChat={handleNewChat}
          onChatDeleted={onChatDeleted}
        />
        <ProjectDocuments
          projectId={project.id}
          onOpen={handleOpenDocument}
          onDeleted={onDocumentDeleted}
        />
      </div>
    </aside>
  );
}
