import { useMutation, useQueryClient } from "@tanstack/react-query";

import { documentsQueryOptions } from "@/integrations/api/projects/queries";

import { uploadDocument } from "../upload-document";

/** Uploads a PDF to a project and shows it in the list of documents. */
export function useUploadDocumentMutation(projectId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (file: File) => uploadDocument(projectId, file),
    onSettled: () =>
      queryClient.invalidateQueries(documentsQueryOptions(projectId)),
  });
}
