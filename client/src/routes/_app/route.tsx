import { useQuery } from "@tanstack/react-query";
import {
  createFileRoute,
  Navigate,
  Outlet,
  redirect,
  useMatches,
  useParams,
} from "@tanstack/react-router";

import { SidebarProvider } from "@/components/ui/sidebar";
import { currentUserQueryOptions } from "@/integrations/api/auth/queries";

import { AppSidebar } from "./-components/app-sidebar";
import { ColumnLayout } from "./-components/column-layout";
import { TopBar } from "./-components/top-bar";
import { useColumnsStore } from "./-hooks/use-columns-store";

export const Route = createFileRoute("/_app")({
  beforeLoad: async ({ context: { queryClient } }) => {
    const user = await queryClient.query({
      ...currentUserQueryOptions(),
      staleTime: "static",
    });

    if (!user) {
      throw redirect({ to: "/login" });
    }
  },
  component: AppLayout,
});

function AppLayout() {
  const { data: user } = useQuery(currentUserQueryOptions());
  const { projectId } = useParams({ strict: false });
  const isPageLoaded = useMatches({
    select: (matches) => matches.at(-1)?.status === "success",
  });
  const isSidebarCollapsed = useColumnsStore(
    (state) => state.columns.projects.isCollapsed
  );
  const isProjectCollapsed = useColumnsStore(
    (state) => state.columns.project.isCollapsed
  );
  const setIsCollapsed = useColumnsStore((state) => state.setIsCollapsed);

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  const hasProjectColumn = isPageLoaded && projectId !== undefined;

  return (
    <SidebarProvider
      className="h-svh"
      open={!isSidebarCollapsed}
      onOpenChange={(isOpen) => setIsCollapsed("projects", !isOpen)}
    >
      <ColumnLayout
        name="projects"
        label="Projects"
        // If both columns are collapsed, the one of the project is opened first.
        isEdgeDisabled={
          hasProjectColumn && isSidebarCollapsed && isProjectCollapsed
        }
        column={<AppSidebar user={user} />}
      >
        <div className="flex h-full flex-col">
          {/* A page has its own bar, but the message that stands in for a missing one does not. */}
          {!isPageLoaded && <TopBar />}
          <Outlet />
        </div>
      </ColumnLayout>
    </SidebarProvider>
  );
}
