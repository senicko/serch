import { useMutation, useQueryClient } from "@tanstack/react-query";

import { renameProject } from "@/features/projects/api";
import {
  projectQueryOptions,
  projectsQueryOptions,
} from "@/features/projects/queries";

export function useRenameProjectMutation(projectId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (name: string) => renameProject(projectId, name),
    onSuccess: (project) => {
      queryClient.setQueryData(
        projectQueryOptions(projectId).queryKey,
        project
      );
      queryClient.invalidateQueries(projectsQueryOptions());
    },
  });
}
