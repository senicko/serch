import { useQuery } from "@tanstack/react-query";

import { EmptyList } from "@/components/empty-list";
import { LoadError } from "@/components/load-error";
import { Spinner } from "@/components/ui/spinner";
import { documentsQueryOptions } from "@/integrations/api/projects/queries";
import type { ProjectDocument } from "@/integrations/api/projects/requests";

import { useUploadDocumentMutation } from "../hooks/use-upload-document-mutation";
import { DocumentList } from "./document-list";
import { UploadDocumentButton } from "./upload-document-button";

interface ProjectDocumentsProps {
  projectId: string;
  onOpen: (document: ProjectDocument) => void;
  onDeleted: (document: ProjectDocument) => void;
}

/** The documents of a project, with a button for uploading more. */
export function ProjectDocuments({
  projectId,
  onOpen,
  onDeleted,
}: ProjectDocumentsProps) {
  const {
    data: documents,
    error,
    refetch,
  } = useQuery(documentsQueryOptions(projectId));
  // The button moves once there is a document, and would lose the error of an upload.
  const uploadMutation = useUploadDocumentMutation(projectId);

  return (
    <div className="flex h-full flex-col">
      {documents?.length === 0 && (
        <EmptyList
          title="No documents yet"
          description="Upload the papers that this project is about."
          actions={
            <UploadDocumentButton
              variant="outline"
              uploadMutation={uploadMutation}
            />
          }
        />
      )}
      {documents && documents.length > 0 && (
        <>
          <div className="border-b p-1.5">
            <UploadDocumentButton
              variant="ghost"
              uploadMutation={uploadMutation}
            />
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto p-1.5">
            <DocumentList
              documents={documents}
              onOpen={onOpen}
              onDeleted={onDeleted}
            />
          </div>
        </>
      )}
      {!documents && !error && (
        <Spinner aria-label="Loading the documents" className="mx-auto mt-4" />
      )}
      {!documents && error && (
        <LoadError message={error.message} onRetry={() => void refetch()} />
      )}
    </div>
  );
}
