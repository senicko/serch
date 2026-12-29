import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, notFound } from "@tanstack/react-router";

import { RouteNotFound } from "@/components/route-not-found";
import { CreateChatButton } from "@/features/projects/components/create-chat-button";
import { DocumentList } from "@/features/projects/components/document-list";
import { UploadDocumentButton } from "@/features/projects/components/upload-document-button";
import { isNotFoundError } from "@/integrations/api";
import {
  documentsQueryOptions,
  projectQueryOptions,
} from "@/integrations/api/projects/queries";

import { Page } from "../../-components/page";
import { PageSection } from "../../-components/page-section";

export const Route = createFileRoute("/_app/projects/$projectId")({
  loader: async ({ context: { queryClient }, params: { projectId } }) => {
    try {
      await Promise.all([
        queryClient.query(projectQueryOptions(projectId)),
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
  const { data: documents } = useSuspenseQuery(
    documentsQueryOptions(projectId)
  );

  return (
    <Page
      title={project.name}
      actions={<CreateChatButton projectId={projectId} />}
    >
      <PageSection
        title="Documents"
        actions={<UploadDocumentButton projectId={projectId} />}
      >
        <DocumentList documents={documents} />
      </PageSection>
    </Page>
  );
}
