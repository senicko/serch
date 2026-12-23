import { useQuery } from "@tanstack/react-query";
import {
  createFileRoute,
  Navigate,
  Outlet,
  redirect,
} from "@tanstack/react-router";

import { SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar";
import { currentUserQueryOptions } from "@/integrations/api/auth/queries";

import { AppSidebar } from "./-components/app-sidebar";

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

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return (
    <SidebarProvider>
      <AppSidebar user={user} />
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 flex h-12 shrink-0 items-center bg-background px-3">
          <SidebarTrigger />
        </header>
        <Outlet />
      </div>
    </SidebarProvider>
  );
}
