import { useMutation, useQueryClient } from "@tanstack/react-query";

import { documentsQueryOptions } from "@/integrations/api/projects/queries";
import {
  deleteDocument,
  type ProjectDocument,
} from "@/integrations/api/projects/requests";

/** Deletes a document and removes it from the list of its project. */
export function useDeleteDocumentMutation(
  document: ProjectDocument,
  onDeleted: () => void
) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => deleteDocument(document.id),
    onSuccess: () => {
      onDeleted();

      const documentsOptions = documentsQueryOptions(document.project_id);

      queryClient.setQueryData(documentsOptions.queryKey, (documents) =>
        documents?.filter(({ id }) => id !== document.id)
      );
      queryClient.invalidateQueries(documentsOptions);
    },
  });
}
