import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useRouter } from "@tanstack/react-router";

import { removeProjectChats } from "@/integrations/api/chats/queries";
import {
  documentsQueryOptions,
  projectQueryOptions,
  projectsQueryOptions,
} from "@/integrations/api/projects/queries";
import { deleteProject } from "@/integrations/api/projects/requests";

/** Deletes a project with everything cached for it, and leaves its page if it is open. */
export function useDeleteProjectMutation(projectId: string) {
  const queryClient = useQueryClient();
  const router = useRouter();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: () => deleteProject(projectId),
    onSuccess: async () => {
      queryClient.setQueryData(projectsQueryOptions().queryKey, (projects) =>
        projects?.filter(({ id }) => id !== projectId)
      );
      queryClient.invalidateQueries(projectsQueryOptions());

      const isProjectOpen = router.matchRoute({
        to: "/projects/$projectId",
        params: { projectId },
      });

      if (isProjectOpen) {
        await navigate({ to: "/", replace: true });
      }

      queryClient.removeQueries(projectQueryOptions(projectId));
      queryClient.removeQueries(documentsQueryOptions(projectId));
      removeProjectChats(queryClient, projectId);
    },
  });
}
