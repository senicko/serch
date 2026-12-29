import { useQuery } from "@tanstack/react-query";
import {
  createFileRoute,
  Navigate,
  Outlet,
  redirect,
  useMatches,
} from "@tanstack/react-router";

import { SidebarProvider } from "@/components/ui/sidebar";
import { currentUserQueryOptions } from "@/integrations/api/auth/queries";

import { AppSidebar } from "./-components/app-sidebar";
import { TopBar } from "./-components/top-bar";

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
  const isPageLoaded = useMatches({
    select: (matches) => matches.at(-1)?.status === "success",
  });

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return (
    <SidebarProvider className="**:data-[slot=sidebar-container]:duration-100 **:data-[slot=sidebar-container]:ease-in-out **:data-[slot=sidebar-gap]:duration-100 **:data-[slot=sidebar-gap]:ease-in-out">
      <AppSidebar user={user} />
      <div className="flex min-w-0 flex-1 flex-col">
        {/* A page has its own bar, but the message that stands in for a missing one does not. */}
        {!isPageLoaded && <TopBar />}
        <Outlet />
      </div>
    </SidebarProvider>
  );
}
