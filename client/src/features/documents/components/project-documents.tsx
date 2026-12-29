import { useQuery } from "@tanstack/react-query";

import {
  ListSection,
  ListSectionEmpty,
  ListSectionError,
  ListSectionSkeleton,
} from "@/components/list-section";
import { FieldError } from "@/components/ui/field";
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
  const uploadMutation = useUploadDocumentMutation(projectId);

  return (
    <ListSection
      title="Documents"
      action={
        <UploadDocumentButton
          isUploading={uploadMutation.isPending}
          onChoose={uploadMutation.mutate}
        />
      }
    >
      {uploadMutation.error && (
        <FieldError className="px-2 pb-1.5 text-xs">
          {uploadMutation.error.message}
        </FieldError>
      )}
      {documents?.length === 0 && (
        <ListSectionEmpty>No documents yet</ListSectionEmpty>
      )}
      {documents && documents.length > 0 && (
        <DocumentList
          documents={documents}
          onOpen={onOpen}
          onDeleted={onDeleted}
        />
      )}
      {!documents && !error && (
        <ListSectionSkeleton label="Loading the documents" />
      )}
      {!documents && error && (
        <ListSectionError
          message={error.message}
          onRetry={() => void refetch()}
        />
      )}
    </ListSection>
  );
}
