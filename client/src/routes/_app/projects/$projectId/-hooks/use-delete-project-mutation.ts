import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";

import { chatKeys } from "@/features/chats/queries";
import { deleteProject } from "@/features/projects/api";
import {
  documentsQueryOptions,
  projectQueryOptions,
  projectsQueryOptions,
} from "@/features/projects/queries";

/** Deletes a project, opens the project list and drops everything cached for the project. */
export function useDeleteProjectMutation(projectId: string) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: () => deleteProject(projectId),
    onSuccess: async () => {
      queryClient.invalidateQueries(projectsQueryOptions());
      await navigate({ to: "/", replace: true });

      queryClient.removeQueries(projectQueryOptions(projectId));
      queryClient.removeQueries(documentsQueryOptions(projectId));
      queryClient.removeQueries({ queryKey: chatKeys.all });
    },
  });
}
