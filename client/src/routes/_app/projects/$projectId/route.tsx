import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, notFound } from "@tanstack/react-router";

import { DeleteDialog } from "@/components/delete-dialog";
import { RenameDialog } from "@/components/rename-dialog";
import { RouteNotFound } from "@/components/route-not-found";
import { chatsQueryOptions } from "@/features/chats/queries";
import { MAX_PROJECT_NAME_LENGTH } from "@/features/projects/api";
import {
  documentsQueryOptions,
  projectQueryOptions,
} from "@/features/projects/queries";
import { isNotFoundError } from "@/integrations/api";

import { Page } from "../../-components/page";
import { PageSection } from "../../-components/page-section";
import { ChatList } from "./-components/chat-list";
import { CreateChatButton } from "./-components/create-chat-button";
import { DocumentList } from "./-components/document-list";
import { useDeleteProjectMutation } from "./-hooks/use-delete-project-mutation";
import { useRenameProjectMutation } from "./-hooks/use-rename-project-mutation";

export const Route = createFileRoute("/_app/projects/$projectId")({
  loader: async ({ context: { queryClient }, params: { projectId } }) => {
    try {
      await Promise.all([
        queryClient.query(projectQueryOptions(projectId)),
        queryClient.query(chatsQueryOptions(projectId)),
        queryClient.query(documentsQueryOptions(projectId)),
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
  const { data: chats } = useSuspenseQuery(chatsQueryOptions(projectId));
  const { data: documents } = useSuspenseQuery(
    documentsQueryOptions(projectId)
  );
  const renameProjectMutation = useRenameProjectMutation(projectId);
  const deleteProjectMutation = useDeleteProjectMutation(projectId);

  return (
    <Page
      title={project.name}
      actions={
        <>
          <RenameDialog
            title="Rename project"
            label="Name"
            currentName={project.name}
            maxLength={MAX_PROJECT_NAME_LENGTH}
            mutation={renameProjectMutation}
          />
          <DeleteDialog
            title="Delete this project?"
            description="Its chats are deleted too. This cannot be undone."
            mutation={deleteProjectMutation}
          />
        </>
      }
    >
      <PageSection
        title="Chats"
        actions={<CreateChatButton projectId={projectId} />}
      >
        <ChatList chats={chats} />
      </PageSection>
      <PageSection title="Documents">
        <DocumentList documents={documents} />
      </PageSection>
    </Page>
  );
}
