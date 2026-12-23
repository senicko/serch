import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";

import {
  projectQueryOptions,
  projectsQueryOptions,
} from "@/integrations/api/projects/queries";
import { createProject } from "@/integrations/api/projects/requests";

/** Creates a project and opens it. */
export function useCreateProjectMutation() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: createProject,
    onSuccess: async (project) => {
      queryClient.setQueryData(
        projectQueryOptions(project.id).queryKey,
        project
      );

      await navigate({
        to: "/projects/$projectId",
        params: { projectId: project.id },
      });

      queryClient.invalidateQueries(projectsQueryOptions());
    },
  });
}
