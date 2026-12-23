import { useMutation, useQueryClient } from "@tanstack/react-query";

import { renameProject } from "@/integrations/api/projects/requests";
import {
  projectQueryOptions,
  projectsQueryOptions,
} from "@/integrations/api/projects/queries";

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
