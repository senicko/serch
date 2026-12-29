import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, notFound } from "@tanstack/react-router";
import { FolderIcon } from "lucide-react";

import { RouteNotFound } from "@/components/route-not-found";
import { Button } from "@/components/ui/button";
import { Chat } from "@/features/chat/components/chat";
import { NewChat } from "@/features/chat/components/new-chat";
import { DocumentViewer } from "@/features/documents/components/document-viewer";
import { ProjectDocuments } from "@/features/documents/components/project-documents";
import { useCollapsedProjectsStore } from "@/features/projects/store/use-collapsed-projects-store";
import { Workspace } from "@/features/workspace/components/workspace";
import { useWorkspaceStore } from "@/features/workspace/store/use-workspace-store";
import type { TabContent } from "@/features/workspace/tabs";
import { isNotFoundError } from "@/integrations/api";
import { getChunkDocumentId } from "@/integrations/api/chunks/requests";
import { projectQueryOptions } from "@/integrations/api/projects/queries";
import { loadMarkdownParser } from "@/lib/markdown-parser";

import { PageHeader } from "../../-components/page-header";
import { TabTitle } from "./-components/tab-title";

export const Route = createFileRoute("/_app/projects/$projectId")({
  loader: async ({ context: { queryClient }, params: { projectId } }) => {
    try {
      await Promise.all([
        queryClient.query(projectQueryOptions(projectId)),
        // Answers that appear late would move the question that a chat opens at.
        loadMarkdownParser(),
      ]);
    } catch (error) {
      throw isNotFoundError(error) ? notFound() : error;
    }
  },
  component: ProjectPage,
  notFoundComponent: () => (
    <RouteNotFound message="This project does not exist." />
  ),
});

function ProjectPage() {
  const { projectId } = Route.useParams();
  const { data: project } = useSuspenseQuery(projectQueryOptions(projectId));
  const openTab = useWorkspaceStore((state) => state.openTab);
  const closeTab = useWorkspaceStore((state) => state.closeTab);
  const replaceTab = useWorkspaceStore((state) => state.replaceTab);
  const expandProject = useCollapsedProjectsStore(
    (state) => state.expandProject
  );

  const handleOpenCitation = (chunkId: string) =>
    openTab(projectId, {
      kind: "document",
      documentId: getChunkDocumentId(chunkId),
      citation: { chunkId, openedAt: Date.now() },
    });

  const renderContent = (content: TabContent) => {
    switch (content.kind) {
      case "chat":
        return (
          <Chat chatId={content.chatId} onOpenCitation={handleOpenCitation} />
        );
      case "new-chat":
        return (
          <div className="h-full overflow-y-auto">
            <div className="mx-auto flex min-h-full w-full max-w-3xl flex-col justify-center px-6 pt-8 pb-[16svh]">
              <NewChat
                projectId={projectId}
                onStarted={({ id }) => {
                  expandProject(projectId);
                  replaceTab(projectId, content, { kind: "chat", chatId: id });
                }}
              />
            </div>
          </div>
        );
      case "documents":
        return (
          <ProjectDocuments
            projectId={projectId}
            onOpen={({ id }) =>
              openTab(projectId, { kind: "document", documentId: id })
            }
            onDeleted={({ id }) =>
              closeTab(projectId, { kind: "document", documentId: id })
            }
          />
        );
      case "document":
        return (
          <DocumentViewer
            documentId={content.documentId}
            citation={content.citation}
          />
        );
    }
  };

  return (
    <>
      <PageHeader
        title={project.name}
        actions={
          <Button
            size="sm"
            variant="outline"
            onClick={() => openTab(projectId, { kind: "documents" })}
          >
            <FolderIcon data-icon="inline-start" />
            Documents
          </Button>
        }
      />
      {/* The panes scroll inside the space that the top bar leaves. */}
      <main className="h-[calc(100svh-(--spacing(12.25)))]">
        <Workspace
          projectId={projectId}
          renderTitle={(content) => (
            <TabTitle projectId={projectId} content={content} />
          )}
          renderContent={renderContent}
        />
      </main>
    </>
  );
}
