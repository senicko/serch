import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useRouter } from "@tanstack/react-router";

import {
  chatQueryOptions,
  removeProjectChats,
} from "@/integrations/api/chats/queries";
import {
  documentsQueryOptions,
  projectQueryOptions,
  projectsQueryOptions,
} from "@/integrations/api/projects/queries";
import { deleteProject } from "@/integrations/api/projects/requests";

/**
 * Deletes a project and drops everything cached for it.
 * Opens the start page if the project or one of its chats was open.
 */
export function useDeleteProjectMutation(projectId: string) {
  const queryClient = useQueryClient();
  const router = useRouter();
  const navigate = useNavigate();

  const isProjectOpen = () => {
    const openParams = router.state.matches.at(-1)?.params;

    if (openParams && "chatId" in openParams) {
      const openChat = queryClient.getQueryData(
        chatQueryOptions(openParams.chatId).queryKey
      );

      return openChat?.project_id === projectId;
    }

    return (
      openParams !== undefined &&
      "projectId" in openParams &&
      openParams.projectId === projectId
    );
  };

  return useMutation({
    mutationFn: () => deleteProject(projectId),
    onSuccess: async () => {
      queryClient.setQueryData(projectsQueryOptions().queryKey, (projects) =>
        projects?.filter(({ id }) => id !== projectId)
      );
      queryClient.invalidateQueries(projectsQueryOptions());

      if (isProjectOpen()) {
        await navigate({ to: "/", replace: true });
      }

      queryClient.removeQueries(projectQueryOptions(projectId));
      queryClient.removeQueries(documentsQueryOptions(projectId));
      removeProjectChats(queryClient, projectId);
    },
  });
}
