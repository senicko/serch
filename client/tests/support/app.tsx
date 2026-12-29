import { QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { render } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";

import { usePendingLoginStore } from "@/features/auth/store/use-pending-login-store";
import { useCollapsedProjectsStore } from "@/features/projects/store/use-collapsed-projects-store";
import { useChatSelectionStore } from "@/features/projects/store/use-chat-selection-store";
import { useWorkspaceStore } from "@/features/workspace/store/use-workspace-store";
import { queryClient, router } from "@/router";

/** Opens the app at a path, with nothing cached, no tabs, collapsed projects or selected chats from before and no delay before failed queries are repeated. */
export function openApp(path: string) {
  queryClient.clear();
  queryClient.setQueryDefaults([], { retryDelay: 0 });
  usePendingLoginStore.getState().clearPendingLogin();
  useCollapsedProjectsStore.setState({ projectIds: [] });
  useChatSelectionStore.setState({
    selectedChatIds: [],
    anchorChatId: undefined,
  });
  useWorkspaceStore.setState({ layouts: {}, pendingChanges: [] });

  const openedRouter = createRouter({
    ...router.options,
    history: createMemoryHistory({ initialEntries: [path] }),
  });

  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={openedRouter} />
    </QueryClientProvider>
  );

  return {
    user: userEvent.setup(),
    getOpenPath: () => openedRouter.state.location.pathname,
  };
}
